import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os
import logging
import traceback
import asyncio
from typing import Optional

from config.config import bot_config 

logger = logging.getLogger(__name__)

MAX_IMAGE_SIZE_BYTES = 8 * 1024 * 1024  # 8MB
MAX_DISCORD_MSG_LEN = 1950

# =================================================================
#                      COOLDOWN DINÂMICO
# =================================================================
def _get_dynamic_cooldown_time(guild_id: Optional[int]) -> float:
    guild_id_str = str(guild_id) if guild_id else "dm"
    guild_configs = bot_config.get("guild_configs", {})
    
    locale = guild_configs.get(
        guild_id_str, 
        {"locale": os.getenv("BOT_DEFAULT_LOCALE", "pt_br").lower()}
    ).get("locale", "pt_br").lower()
    
    config_ai = bot_config.get(f"locales.{locale}.ai", {})
    
    return float(config_ai.get("limits", {}).get("cooldown_seconds", 30.0))

def slash_cooldown_factory(interaction: discord.Interaction) -> Optional[app_commands.Cooldown]:
    tempo = _get_dynamic_cooldown_time(interaction.guild_id)
    return app_commands.Cooldown(1, tempo)

def prefix_cooldown_factory(message: discord.Message) -> Optional[commands.Cooldown]:
    guild_id = message.guild.id if message.guild else None
    tempo = _get_dynamic_cooldown_time(guild_id)
    return commands.Cooldown(1, tempo)

class ChatAI(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

        api_key = os.getenv("AI_API_KEY")
        if not api_key:
            logger.warning("Variável 'AI_API_KEY' não encontrada. A IA não vai funcionar.")
        self.client = genai.Client(api_key=api_key) if api_key else None

        canal_id = os.getenv("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

    # =================================================================
    #                               config
    # =================================================================
    def _get_guild_data(self, guild_id: str) -> dict:
        guild_configs = bot_config.get("guild_configs", {})
        return guild_configs.get(
            guild_id, 
            {
                "locale": os.getenv("BOT_DEFAULT_LOCALE", "pt_br").lower(),
                "model_name": os.getenv("AI_MODEL_NAME", "gemini-2.5-flash")
            }
        )

    def _get_translation(self, locale: str, section: str, key: str, **kwargs) -> str:
        locale_data = bot_config.get(f"locales.{locale}.ai", {})
        text = locale_data.get(section, {}).get(key, f"[Missing: {section}.{key} for {locale}]")
        return text.format(**kwargs) if kwargs else text

    # =================================================================
    #                        UTILITÁRIOS
    # =================================================================
    def _chunk_text(self, text: str, max_length: int) -> list[str]:
        chunks = []
        while len(text) > max_length:
            split_index = text.rfind('\n', 0, max_length)
            if split_index == -1:
                split_index = text.rfind(' ', 0, max_length)
                if split_index == -1:
                    split_index = max_length

            chunks.append(text[:split_index])
            text = text[split_index:].lstrip()

        if text:
            chunks.append(text)
        return chunks

    # =================================================================
    #                    MOTOR PRINCIPAL DA IA
    # =================================================================
    async def _gerar_resposta(self, guild_id: Optional[int], channel_id: int, ask: Optional[str], img: Optional[discord.Attachment], enviar_mensagem_func):
        guild_id_str = str(guild_id) if guild_id else "dm"
        guild_data = self._get_guild_data(guild_id_str)
        current_locale = guild_data["locale"]
        current_model = guild_data["model_name"]

        def msg(k, **kw): return self._get_translation(current_locale, "messages", k, **kw)
        def prompt(k, **kw): return self._get_translation(current_locale, "prompts", k, **kw)

        if not self.client:
            await enviar_mensagem_func(msg("api_key_missing"))
            return

        if self.canal_permitido_id and channel_id != self.canal_permitido_id:
            await enviar_mensagem_func(msg("wrong_channel", channel_id=self.canal_permitido_id))
            return

        if not ask and not img:
            await enviar_mensagem_func(msg("empty_prompt"))
            return

        config_ai = bot_config.get(f"locales.{current_locale}.ai", {})
        limits = config_ai.get("limits", {"max_image_size_bytes": MAX_IMAGE_SIZE_BYTES})

        if img:
            is_valid_type = img.content_type and img.content_type.startswith('image/')
            max_size = limits.get("max_image_size_bytes", MAX_IMAGE_SIZE_BYTES) 

            if not is_valid_type or img.size > max_size:
                max_mb = f"{max_size / (1024*1024):.0f}"
                await enviar_mensagem_func(msg("invalid_image", max_mb=max_mb))
                return

        try:
            conteudo_para_enviar = []

            if ask:
                conteudo_para_enviar.append(ask)
            elif img and not ask:
                conteudo_para_enviar.append(prompt("default_image_analysis"))

            if img:
                bytes_image = await img.read()
                dados_image = types.Part.from_bytes(data=bytes_image, mime_type=img.content_type or "image/png")
                conteudo_para_enviar.append(dados_image)

            avatar_url = self.bot.user.display_avatar.url if self.bot.user and self.bot.user.display_avatar else "Nenhuma URL"
            desc_foto = config_ai.get("bot_avatar_desc", "")

            # =================================================================
            #                    CARREGAMENTO DA PERSONA
            # =================================================================
            caminho_persona = os.path.join("locales", current_locale, "persona.txt")
            
            try:
                with open(caminho_persona, "r", encoding="utf-8") as f:
                    instrucao_dinamica = f.read()
            except FileNotFoundError:
                logger.warning(f"Arquivo de persona não encontrado em: {caminho_persona}")
                instrucao_dinamica = "Você é uma assistente virtual útil." # Fallback de segurança
            
            template_injecao = prompt("system_injection_template", avatar_url=avatar_url, desc_foto=desc_foto)

            if template_injecao and not template_injecao.startswith("[Missing"):
                instrucao_dinamica += f"\n\n{template_injecao}"

            api_config = types.GenerateContentConfig(system_instruction=instrucao_dinamica)

            response = await self.client.aio.models.generate_content(
                model=current_model,
                contents=conteudo_para_enviar,
                config=api_config
            )

            texto_resposta = response.text if response.text else msg("ignored")
            tamanho_maximo = limits.get("max_message_length", MAX_DISCORD_MSG_LEN)

            if len(texto_resposta) > tamanho_maximo:
                chunks = self._chunk_text(texto_resposta, tamanho_maximo)
                for chunk in chunks:
                    await enviar_mensagem_func(chunk)
            else:
                await enviar_mensagem_func(texto_resposta)

        except Exception as e:
            logger.error(f"Erro ao gerar resposta da API: {e}\n{traceback.format_exc()}")
            await enviar_mensagem_func(msg("internal_error", error=str(e))) 

    # =================================================================
    #               COMANDOS DE CONFIGURAÇÃO VIA SLASH
    # =================================================================
    @app_commands.command(name="ai_config", description="Altera o modelo da Inteligência Artificial.")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.choices(
        model_name=[
            app_commands.Choice(name="Gemini 2.5 Flash (Padrão)", value="gemini-2.5-flash"),
            app_commands.Choice(name="Gemini 2.5 Pro (Avançado)", value="gemini-2.5-pro")
        ]
    )
    async def ai_config(self, interaction: discord.Interaction, model_name: str = None):
        guild_id_str = str(interaction.guild_id)
        config_atual = self._get_guild_data(guild_id_str)

        if not model_name:
            await interaction.response.send_message(
                f"🔧 **Configuração Atual da IA:**\n"
                f"🧠 Modelo: `{config_atual['model_name']}`\n"
                f"*(O idioma do servidor é gerenciado separadamente)*", 
                ephemeral=True
            )
            return

        todas_configs = bot_config.get("guild_configs", {})
        config_atual["model_name"] = model_name
        todas_configs[guild_id_str] = config_atual

        bot_config.set("guild_configs", todas_configs)
        
        sucesso = await bot_config.save("guild_configs")

        if sucesso:
            await interaction.response.send_message(
                f"✅ **Modelo atualizado com sucesso!**\n"
                f"🧠 Novo modelo definido para: `{model_name}`", 
                ephemeral=True
            )
        else:
            await interaction.response.send_message("❌ Houve um erro ao salvar a configuração.", ephemeral=True)

    # =================================================================
    #                        COMANDOS DA IA
    # =================================================================
    @commands.command(name="ai", aliases=["ia"])
    @commands.dynamic_cooldown(prefix_cooldown_factory, commands.BucketType.user)
    async def prefix_ai(self, ctx: commands.Context, *, ask: str = None):
        img = ctx.message.attachments[0] if ctx.message.attachments else None
        async with ctx.typing():
            await self._gerar_resposta(ctx.guild.id if ctx.guild else None, ctx.channel.id, ask, img, ctx.reply)

    @prefix_ai.error
    async def prefix_ai_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.CommandOnCooldown):
            guild_id_str = str(ctx.guild.id) if ctx.guild else "dm"
            guild_data = self._get_guild_data(guild_id_str)
            msg_cooldown = self._get_translation(guild_data["locale"], "messages", "cooldown", retry_after=f"{error.retry_after:.1f}")
            await ctx.reply(msg_cooldown)

    @app_commands.command(name="ai", description="Converse com a IA. Envie texto, imagem, ou os dois!")
    @app_commands.guild_only()
    @app_commands.checks.dynamic_cooldown(slash_cooldown_factory, key=lambda i: i.user.id)
    async def slash_ai(self, interaction: discord.Interaction, ask: str = None, img: discord.Attachment = None):
        await interaction.response.defer(thinking=True)
        await self._gerar_resposta(interaction.guild_id, interaction.channel_id, ask, img, interaction.followup.send)

    @slash_ai.error
    async def slash_ai_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        guild_id_str = str(interaction.guild_id) if interaction.guild_id else "dm"
        guild_data = self._get_guild_data(guild_id_str)
        locale = guild_data["locale"]

        if isinstance(error, app_commands.CommandOnCooldown):
            msg = self._get_translation(locale, "messages", "cooldown", retry_after=f"{error.retry_after:.1f}")
        else:
            logger.error(f"Erro no comando /ai: {error}")
            msg = self._get_translation(locale, "messages", "unexpected_error")

        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

async def setup(bot):
    await bot.add_cog(ChatAI(bot))
