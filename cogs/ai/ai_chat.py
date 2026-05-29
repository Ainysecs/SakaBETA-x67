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

logger = logging.getLogger(__name__)

class ChatAI(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

        api_key = os.getenv("AI_API_KEY")
        if not api_key:
            logger.warning("Variável de ambiente 'AI_API_KEY' não encontrada. A IA não vai funcionar.")
        self.client = genai.Client(api_key=api_key)

        canal_id = os.getenv("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

        self.base_dir = Path.cwd() / "config" / "locales" / "pt_br" / "ai"
        self.config_ai = self._carregar_config_ai()
        self.personalidade = self._carregar_persona()

    def _carregar_config_ai(self):
        caminho_config = self.base_dir / "config_ai.json"
        try:
            with open(caminho_config, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"messages": {}, "prompts": {}, "limits": {"max_image_size_bytes": 8388608}}
        except Exception as e:
            logger.error(f"Falha ao carregar {caminho_config}: {e}")
            return {"messages": {}, "prompts": {}, "limits": {"max_image_size_bytes": 8388608}}

    def _carregar_persona(self):
        caminho_persona = self.base_dir / "saka_persona.txt"
        try:
            with open(caminho_persona, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            return ""
        except Exception as e:
            logger.error(f"Falha ao carregar {caminho_persona}: {e}")
            return ""

    # =================================================================
    # MOTOR PRINCIPAL DA IA (Usado tanto pelo / quanto pelo !)
    # =================================================================
    async def _gerar_resposta(self, user_id: int, channel_id: int, ask: str, img: discord.Attachment, enviar_mensagem_func):
        msgs = self.config_ai.get("messages", {})
        prompts = self.config_ai.get("prompts", {})
        limits = self.config_ai.get("limits", {})

        if self.canal_permitido_id and channel_id != self.canal_permitido_id:
            msg_canal = msgs.get("wrong_channel", "Canal errado.").replace("{channel_id}", str(self.canal_permitido_id))
            await enviar_mensagem_func(msg_canal)
            return

        if not ask and not img:
            await enviar_mensagem_func(msgs.get("empty_prompt", "Texto ou imagem necessários."))
            return

        if img:
            is_valid_type = img.content_type and img.content_type.startswith('image/')
            max_size = limits.get("max_image_size_bytes", 8388608) 
            is_valid_size = img.size <= max_size

            if not is_valid_type or not is_valid_size:
                max_mb = f"{max_size / (1024*1024):.0f}"
                msg_img = msgs.get("invalid_image", "Imagem inválida.").replace("{max_mb}", max_mb)
                await enviar_mensagem_func(msg_img)
                return

        try:
            conteudo_para_enviar = []

            if ask:
                conteudo_para_enviar.append(ask)
            elif img and not ask:
                texto_padrao = prompts.get("default_image_analysis", "Analise esta imagem.")
                conteudo_para_enviar.append(texto_padrao)

            if img:
                bytes_image = await img.read()
                dados_image = types.Part.from_bytes(
                    data=bytes_image,
                    mime_type=img.content_type or "image/png",
                )
                conteudo_para_enviar.append(dados_image)

            # --- INJEÇÃO DE CONTEXTO ---
            avatar_url = self.bot.user.display_avatar.url if self.bot.user.display_avatar else "Nenhuma URL"
            desc_foto = self.config_ai.get("bot_avatar_desc", "")
            
            instrucao_dinamica = self.personalidade
            template_injecao = prompts.get("system_injection_template", "")
            
            if template_injecao:
                injecao_formatada = template_injecao.replace("{avatar_url}", avatar_url).replace("{desc_foto}", desc_foto)
                instrucao_dinamica += injecao_formatada

            api_config = types.GenerateContentConfig(system_instruction=instrucao_dinamica)
            # --- FIM DA INJEÇÃO ---

            response = await self.client.aio.models.generate_content(
                model='gemini-2.5-flash',
                contents=conteudo_para_enviar,
                config=api_config
            )

            texto_resposta = response.text if response.text else msgs.get("ignored", "...")

            tamanho_maximo = 1950 
            if len(texto_resposta) > tamanho_maximo:
                chunks = [texto_resposta[i:i + tamanho_maximo] for i in range(0, len(texto_resposta), tamanho_maximo)]
                for chunk in chunks:
                    await enviar_mensagem_func(chunk)
            else:
                await enviar_mensagem_func(texto_resposta)

        except Exception as e:
            logger.error(f"Erro ao gerar resposta da API: {e}\n{traceback.format_exc()}")
            erro_msg = msgs.get("internal_error", "Erro interno.").replace("{error}", str(e))
            await enviar_mensagem_func(erro_msg)


    # =================================================================
    # 1. COMANDO DE PREFIXO (!ai ou !ia)
    # =================================================================
    @commands.command(name="ai", aliases=["ia"])
    @commands.cooldown(1, 30.0, commands.BucketType.user)
    async def prefix_ai(self, ctx: commands.Context, *, ask: str = None):
        img = ctx.message.attachments[0] if ctx.message.attachments else None

        async with ctx.typing():
            await self._gerar_resposta(
                user_id=ctx.author.id,
                channel_id=ctx.channel.id,
                ask=ask,
                img=img,
                enviar_mensagem_func=ctx.reply
            )

    @prefix_ai.error
    async def prefix_ai_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.CommandOnCooldown):
            msgs = self.config_ai.get("messages", {})
            msg_cooldown = msgs.get("cooldown", "Aguarde.").replace("{retry_after}", f"{error.retry_after:.1f}")
            await ctx.reply(msg_cooldown)


    # =================================================================
    # 2. SLASH COMMAND (/ai)
    # =================================================================
    @app_commands.command(name="ai", description="Converse com a Saka. Envie texto, imagem, ou os dois!")
    @app_commands.guild_only()
    @app_commands.describe(
        ask="O que você quer perguntar/falar com a Saka?",
        img="Uma imagem para ela analisar (opcional)"
    )
    @app_commands.checks.cooldown(1, 30.0, key=lambda i: i.user.id)
    async def slash_ai(self, interaction: discord.Interaction, ask: str = None, img: discord.Attachment = None):
        await interaction.response.defer(thinking=True)

        await self._gerar_resposta(
            user_id=interaction.user.id,
            channel_id=interaction.channel_id,
            ask=ask,
            img=img,
            enviar_mensagem_func=interaction.followup.send
        )

    @slash_ai.error
    async def slash_ai_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self.config_ai.get("messages", {})
        
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = msgs.get("cooldown", "Aguarde.").replace("{retry_after}", f"{error.retry_after:.1f}")
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
            return

        logger.error(f"Erro no comando /ai: {error}")
        msg_erro = msgs.get("unexpected_error", "Erro inesperado.")
        if interaction.response.is_done():
            await interaction.followup.send(msg_erro, ephemeral=True)
        else:
            await interaction.response.send_message(msg_erro, ephemeral=True)

async def setup(bot):
    await bot.add_cog(ChatAI(bot))
