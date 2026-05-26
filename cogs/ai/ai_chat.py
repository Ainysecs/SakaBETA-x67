import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os
import json
import logging
import traceback
from pathlib import Path

# Configurando o Logger para este arquivo
logger = logging.getLogger(__name__)

class ChatAI(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        
        # INICIA A API
        api_key = os.getenv("AI_API_KEY")
        if not api_key:
            logger.warning("Variável de ambiente 'AI_API_KEY' não encontrada. A IA não vai funcionar.")
        self.client = genai.Client(api_key=api_key)

        # CACHE DO CANAL PERMITIDO
        canal_id = os.getenv("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

        # CONFIGURAÇÃO DOS DIRETÓRIOS BASE
        # Usa Path.cwd() para pegar a pasta raiz de onde o bot está sendo rodado
        self.base_dir = Path.cwd() / "config" / "locales" / "pt_br" / "ai"
        self.config_ai = self._carregar_config_ai()
        self.personalidade = self._carregar_persona()

    def _carregar_config_ai(self):
        """Lê o arquivo de configuração e mensagens. Retorna um dict padrão se falhar."""
        caminho_config = self.base_dir / "config_ai.json"
        try:
            with open(caminho_config, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"Arquivo de config não encontrado em: {caminho_config}. Usando fallback.")
            return {"messages": {}, "limits": {"max_image_size_bytes": 5242880}}
        except Exception as e:
            logger.error(f"Falha ao carregar {caminho_config}: {e}")
            return {"messages": {}, "limits": {"max_image_size_bytes": 5242880}}

    def _carregar_persona(self):
        """Lê o arquivo txt contendo a persona da IA. Retorna string padrão se falhar."""
        caminho_persona = self.base_dir / "saka_persona.txt"
        try:
            with open(caminho_persona, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            logger.warning(f"Arquivo de persona não encontrado em: {caminho_persona}. Usando fallback.")
            return "Você é uma assistente útil e amigável."
        except Exception as e:
            logger.error(f"Falha ao carregar {caminho_persona}: {e}")
            return "Você é uma assistente útil e amigável."

    @app_commands.command(name="ai", description="Converse com a Saka. Envie texto, imagem, ou os dois juntos!")
    @app_commands.guild_only()
    @app_commands.describe(
        ask="O que você quer perguntar/falar com a Saka?",
        img="Uma imagem para ela analisar (opcional)"
    )
    # Cooldown ajustado: 1 uso a cada 30 segundos por usuário
    @app_commands.checks.cooldown(1, 30.0, key=lambda i: i.user.id)
    async def question_ai(
        self,
        interaction: discord.Interaction,
        ask: str = None,
        img: discord.Attachment = None
    ):
        msgs = self.config_ai.get("messages", {})
        limits = self.config_ai.get("limits", {})

        # === 1. VALIDAÇÕES PRÉ-DEFER ===

        # Validação de Canal Restrito (Se configurado)
        if self.canal_permitido_id and interaction.channel_id != self.canal_permitido_id:
            msg_canal = msgs.get("wrong_channel", "❌ Canal incorreto! Use: <#{channel_id}>").replace("{channel_id}", str(self.canal_permitido_id))
            await interaction.response.send_message(msg_canal, ephemeral=True)
            return

        # Validação de Conteúdo Vazio
        if not ask and not img:
            await interaction.response.send_message(
                "❌ **Ops!** Você precisa me enviar um texto, uma imagem, ou os dois juntos.", 
                ephemeral=True
            )
            return

        # Validação de Segurança da Imagem
        if img:
            is_valid_type = img.content_type and img.content_type.startswith('image/')
            # Fallback seguro para 5MB caso o limite não esteja no JSON
            max_size = limits.get("max_image_size_bytes", 5242880) 
            is_valid_size = img.size <= max_size

            if not is_valid_type or not is_valid_size:
                await interaction.response.send_message(
                    msgs.get("invalid_image", f"❌ A imagem enviada é inválida ou passa do limite de {max_size / (1024*1024):.0f}MB."), 
                    ephemeral=True
                )
                return

        # === 2. DEFER (Mostra o bot "Pensando...") ===
        await interaction.response.defer(thinking=True)

        # === 3. PROCESSAMENTO NA API GENAI ===
        try:
            conteudo_para_enviar = []

            if ask:
                conteudo_para_enviar.append(ask)

            if img:
                bytes_image = await img.read()
                dados_image = types.Part.from_bytes(
                    data=bytes_image,
                    mime_type=img.content_type,
                )
                conteudo_para_enviar.append(dados_image)

            # Aplica a Persona
            api_config = types.GenerateContentConfig(system_instruction=self.personalidade)

            # Chamada assíncrona da API
            response = await self.client.aio.models.generate_content(
                model='gemini-2.5-flash',
                contents=conteudo_para_enviar,
                config=api_config
            )

            texto_resposta = response.text if response.text else msgs.get("ignored", "A Saka apenas te olhou e ignorou...")

            # === 4. ENVIO SEGURO COM DIVISÃO DE CARACTERES (CHUNKING) ===
            tamanho_maximo = 1950 # Deixa 50 caracteres de folga
            
            if len(texto_resposta) > tamanho_maximo:
                # Cria uma lista com pedaços do texto sem quebrar o limite do Discord
                chunks = [texto_resposta[i:i + tamanho_maximo] for i in range(0, len(texto_resposta), tamanho_maximo)]
                for chunk in chunks:
                    await interaction.followup.send(chunk)
            else:
                await interaction.followup.send(texto_resposta)

        except Exception as e:
            # Em caso de erro na API, registra internamente e avisa o usuário sutilmente
            logger.error(f"Erro ao gerar resposta da API: {e}\n{traceback.format_exc()}")
            erro_msg = msgs.get("internal_error", "❌ Ocorreu um erro interno na IA. Tente novamente mais tarde.")
            
            if interaction.response.is_done():
                await interaction.followup.send(erro_msg, ephemeral=True)
            else:
                await interaction.response.send_message(erro_msg, ephemeral=True)

    # === 5. TRATAMENTO DE ERROS GLOBAIS DO COMANDO ===
    @question_ai.error
    async def ai_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self.config_ai.get("messages", {})
        
        # 5.1 Captura erro de Cooldown
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = msgs.get("cooldown", "⏳ Calma lá! Aguarde {retry_after} segundos para falar comigo de novo.").replace("{retry_after}", f"{error.retry_after:.1f}")
            
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
            return

        # 5.2 Captura QUALQUER OUTRO erro inesperado (Genérico)
        logger.error(f"Erro não tratado no comando /ai: {error}\n{traceback.format_exc()}")
        
        msg_erro_generico = "⚠️ Ocorreu um erro inesperado na matriz. Os devs já foram avisados via log!"
        
        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg_erro_generico, ephemeral=True)
            else:
                await interaction.response.send_message(msg_erro_generico, ephemeral=True)
        except Exception as falha_critica:
            logger.critical(f"A interação já falhou completamente. Não foi possível avisar o usuário: {falha_critica}")

async def setup(bot):
    await bot.add_cog(ChatAI(bot))