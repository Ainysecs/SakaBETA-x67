import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os
import json

class ChatAI(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

        # INICIA A API
        self.client = genai.Client(api_key=os.getenv("AI_API_KEY"))

        # CACHE DO CANAL PERMITIDO
        canal_id = os.getenv("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

        # CARREGA CONFIGURAÇÕES E PERSONA (Cache em memória para performance)
        self.config_ai = self._carregar_config_ai()
        self.personalidade = self._carregar_persona()

    def _carregar_config_ai(self):
        """Lê o arquivo de configuração e mensagens."""
        caminho_config = "config/locales/pt_br/ai/config_ai.json"
        try:
            with open(caminho_config, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[Erro] Falha ao carregar {caminho_config}: {e}")
            # Fallback seguro caso o arquivo não seja encontrado ou tenha erro de sintaxe
            return {"messages": {}, "limits": {"max_image_size_bytes": 5242880}}

    def _carregar_persona(self):
        """Lê o arquivo txt contendo a persona da Saka."""
        caminho_persona = "config/locales/pt_br/ai/saka_persona.txt"
        try:
            with open(caminho_persona, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            print(f"[Erro] Falha ao carregar {caminho_persona}: {e}")
            return "Você é uma assistente útil."

    @app_commands.command(name="ai", description="Fale com a Saka ou envie uma imagem para ela julgar.")
    @app_commands.guild_only()
    @app_commands.describe(
        ask="O que você quer falar com a Saka?",
        img="Envie uma imagem para ela julgar"
    )
    # 1. Cooldown ajustado para 30 segundos
    @app_commands.checks.cooldown(1, 30.0, key=lambda i: i.user.id)
    async def question_ai(
        self,
        interaction: discord.Interaction,
        ask: str = None,               # 2. Renomeado para 'ask'
        img: discord.Attachment = None # 3. Renomeado para 'img'
    ):
        msgs = self.config_ai.get("messages", {})
        limits = self.config_ai.get("limits", {})

        # === 1. VALIDAÇÕES PRÉ-DEFER ===
        
        # Validação do Canal
        if self.canal_permitido_id and interaction.channel_id != self.canal_permitido_id:
            msg_canal = msgs.get("wrong_channel", "Canal incorreto: <#{channel_id}>").replace("{channel_id}", str(self.canal_permitido_id))
            await interaction.response.send_message(msg_canal, ephemeral=True)
            return

        # 4. Validação Exclusiva (Obrigatório o uso de UMA, e apenas uma opção)
        if bool(ask) == bool(img):
            # Se (ask e img) estiverem preenchidos, ou (nenhum dos dois) estiver preenchido:
            await interaction.response.send_message(
                "❌ **Uso incorreto:** Por favor, envie **apenas** texto (`ask`) **OU** apenas imagem (`img`).", 
                ephemeral=True
            )
            return

        # Validação da Imagem (Tamanho e Tipo)
        if img:
            is_valid_type = img.content_type and img.content_type.startswith('image/')
            is_valid_size = img.size <= limits.get("max_image_size_bytes", 5242880)

            if not is_valid_type or not is_valid_size:
                await interaction.response.send_message(msgs.get("invalid_image", "❌ Imagem inválida ou excede o limite de tamanho."), ephemeral=True)
                return

        # === 2. DEFER (Mostra o "Pensando...") ===
        await interaction.response.defer(thinking=True)

        # === 3. PROCESSAMENTO API ===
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

            api_config = types.GenerateContentConfig(system_instruction=self.personalidade)

            response = await self.client.aio.models.generate_content(
                model='gemini-2.5-flash',
                contents=conteudo_para_enviar,
                config=api_config
            )

            texto_resposta = response.text if response.text else msgs.get("ignored", "A Saka te ignorou...")

            # === 4. ENVIO E CORTE SEGURO DO DISCORD ===
            if len(texto_resposta) > 2000:
                corte_seguro = texto_resposta[:1950]
                ultimo_ponto = corte_seguro.rfind('.')
                if ultimo_ponto != -1:
                    await interaction.followup.send(corte_seguro[:ultimo_ponto + 1] + msgs.get("cut_suffix", " (continua...)"))
                else:
                    await interaction.followup.send(corte_seguro + "...")
            else:
                await interaction.followup.send(texto_resposta)

        except Exception as e:
            erro_msg = msgs.get("internal_error", "Ocorreu um erro interno: {error}").replace("{error}", str(e))
            await interaction.followup.send(erro_msg, ephemeral=True)

    @question_ai.error
    async def ai_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        # Captura específica para o cooldown
        if isinstance(error, app_commands.CommandOnCooldown):
            msgs = self.config_ai.get("messages", {})
            msg = msgs.get("cooldown", "Aguarde {retry_after} segundos para usar de novo.").replace("{retry_after}", f"{error.retry_after:.1f}")
            await interaction.response.send_message(msg, ephemeral=True)

async def setup(bot):
    await bot.add_cog(ChatAI(bot))
