import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os
import logging
import traceback
import asyncio
import copy
from typing import Optional, Dict

from config.config import bot_config

logger = logging.getLogger(__name__)

# =================================================================
#                      CONSTANTES PADRÃO
# =================================================================
MAX_IMAGE_SIZE_BYTES = 8 * 1024 * 1024  # 8MB
MAX_DISCORD_MSG_LEN = 1950
MAX_ASK_LENGTH = 2000
IMAGE_READ_TIMEOUT = 10.0
DEFAULT_COOLDOWN_SECONDS = 30.0

# =================================================================
#                  LOCALE PADRÃO DO MÓDULO IA
# =================================================================
DEFAULT_AI_LOCALE = {
    "messages": {
        "api_key_missing": "❌ A chave da API não está configurada.",
        "wrong_channel": "❌ Use o canal <#{channel_id}>.",
        "empty_prompt": "❌ Envie um texto ou uma imagem.",
        "ask_too_long": "❌ O texto é muito longo (máx. {max_length} caracteres).",
        "invalid_image": "❌ Imagem inválida ou muito grande (máx. {max_mb} MB).",
        "image_read_timeout": "❌ Tempo esgotado ao baixar a imagem.",
        "internal_error": "❌ Erro interno: {error}",
        "ignored": "Sem resposta da IA.",
        "cooldown": "⏳ Aguarde {retry_after}s antes de usar novamente.",
        "unexpected_error": "❌ Ocorreu um erro inesperado."
    },
    "prompts": {
        "default_image_analysis": "Descreva esta imagem em detalhes.",
        "system_injection_template": "Avatar: {avatar_url}\nDescrição: {desc_foto}"
    },
    "limits": {
        "max_image_size_bytes": MAX_IMAGE_SIZE_BYTES,
        "max_message_length": MAX_DISCORD_MSG_LEN,
        "cooldown_seconds": DEFAULT_COOLDOWN_SECONDS
    },
    "bot_avatar_desc": ""
}

# =================================================================
#                      COOLDOWN DINÂMICO
# =================================================================
def _get_ai_locale_for_cooldown(locale: str) -> dict:
    """Retorna o locale da IA (com fallback) para uso no cooldown."""
    custom = bot_config.get(f"locales.{locale}.ai", {})
    if not isinstance(custom, dict):
        custom = {}
    merged = copy.deepcopy(DEFAULT_AI_LOCALE)
    for section in ("messages", "prompts", "limits"):
        if section in custom and isinstance(custom[section], dict):
            merged[section].update(custom[section])
    if "bot_avatar_desc" in custom:
        merged["bot_avatar_desc"] = custom["bot_avatar_desc"]
    return merged

def _get_dynamic_cooldown_time(guild_id: Optional[int]) -> float:
    guild_id_str = str(guild_id) if guild_id else "dm"
    guild_configs = bot_config.get("guild_configs", {})

    locale = guild_configs.get(
        guild_id_str,
        {"locale": os.getenv("BOT_DEFAULT_LOCALE", "pt_br").lower()}
    ).get("locale", "pt_br").lower()

    config_ai = _get_ai_locale_for_cooldown(locale)
    return float(config_ai.get("limits", {}).get("cooldown_seconds", DEFAULT_COOLDOWN_SECONDS))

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

        # Cache para persona e locks para evitar race condition
        self._persona_cache: Dict[str, str] = {}
        self._persona_locks: Dict[str, asyncio.Lock] = {}

    # =================================================================
    #                          CONFIG / LOCALE
    # =================================================================
    def _get_guild_data(self, guild_id: str) -> dict:
        """Retorna dados do servidor (locale e modelo), com fallback."""
        guild_configs = bot_config.get("guild_configs", {})
        return guild_configs.get(
            guild_id,
            {
                "locale": os.getenv("BOT_DEFAULT_LOCALE", "pt_br").lower(),
                "model_name": os.getenv("AI_MODEL_NAME", "gemini-2.5-flash")
            }
        )

    def _get_ai_locale(self, locale: str) -> dict:
        """Retorna o dicionário completo de configurações da IA para o locale, com fallback."""
        return _get_ai_locale_for_cooldown(locale)

    def _get_translation(self, locale: str, section: str, key: str, **kwargs) -> str:
        """Obtém uma mensagem ou prompt traduzido, com interpolação."""
        locale_data = self._get_ai_locale(locale)
        text = locale_data.get(section, {}).get(key, f"[Missing: {section}.{key}]")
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

    async def _load_persona(self, locale: str) -> str:
        """Carrega (ou retorna do cache) o conteúdo da persona para o locale."""
        if locale in self._persona_cache:
            return self._persona_cache[locale]

        lock = self._persona_locks.setdefault(locale, asyncio.Lock())
        async with lock:
            if locale in self._persona_cache:
                return self._persona_cache[locale]

            caminho_persona = os.path.join("locales", locale, "persona.txt")
            try:
                with open(caminho_persona, "r", encoding="utf-8") as f:
                    persona = f.read()
            except FileNotFoundError:
                logger.warning(f"Arquivo de persona não encontrado em: {caminho_persona}")
                persona = "Você é uma assistente virtual útil."

            self._persona_cache[locale] = persona
            return persona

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

        # Limpa o texto
        if ask is not None:
            ask = ask.strip()
        if not ask and not img:
            await enviar_mensagem_func(msg("empty_prompt"))
            return

        # Obtém configurações (limites, bot_avatar_desc etc.)
        config_ai = self._get_ai_locale(current_locale)
        limits = config_ai.get("limits", {})

        # Validação do tamanho do texto
        if ask and len(ask) > MAX_ASK_LENGTH:
            await enviar_mensagem_func(msg("ask_too_long", max_length=MAX_ASK_LENGTH))
            return

        # Validação da imagem
        if img:
            is_valid_type = img.content_type and img.content_type.startswith('image/')
            max_size = limits.get("max_image_size_bytes", MAX_IMAGE_SIZE_BYTES)

            if not is_valid_type or img.size > max_size:
                max_mb = f"{max_size / (1024*1024):.0f}"
                await enviar_mensagem_func(msg("invalid_image", max_mb=max_mb))
                return

        try:
            # =================================================================
            #  CONSTRUÇÃO DO CONTEÚDO PARA A API (multimodal)
            # =================================================================
            parts = []

            if ask:
                parts.append(types.Part(text=ask))
            elif img:
                parts.append(types.Part(text=prompt("default_image_analysis")))

            if img:
                try:
                    bytes_image = await asyncio.wait_for(img.read(), timeout=IMAGE_READ_TIMEOUT)
                except asyncio.TimeoutError:
                    await enviar_mensagem_func(msg("image_read_timeout"))
                    return

                image_blob = types.Blob(
                    mime_type=img.content_type or "image/png",
                    data=bytes_image
                )
                parts.append(types.Part(inline_data=image_blob))

            conteudo_para_enviar = types.Content(role="user", parts=parts)

            avatar_url = self.bot.user.display_avatar.url if self.bot.user and self.bot.user.display_avatar else "Nenhuma URL"
            desc_foto = config_ai.get("bot_avatar_desc", "")

            # =================================================================
            #                    CARREGAMENTO DA PERSONA (com cache)
            # =================================================================
            instrucao_dinamica = await self._load_persona(current_locale)

            template_injecao = prompt("system_injection_template", avatar_url=avatar_url, desc_foto=desc_foto)
            if template_injecao and not template_injecao.startswith("[Missing"):
                instrucao_dinamica += f"\n\n{template_injecao}"

            api_config = types.GenerateContentConfig(system_instruction=instrucao_dinamica)

            # =================================================================
            #                    CHAMADA À API
            # =================================================================
            response = await self.client.aio.models.generate_content(
                model=current_model,
                contents=conteudo_para_enviar,
                config=api_config
            )

            try:
                texto_resposta = response.text if response.text else msg("ignored")
            except (AttributeError, IndexError):
                texto_resposta = msg("ignored")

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
    # Grupo principal /ai
    ai_group = app_commands.Group(
        name="ai",
        description="Comandos relacionados à Inteligência Artificial",
        guild_only=True
    )

    @ai_group.command(name="config", description="Altera o modelo da Inteligência Artificial.")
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

        # Ajuste para caso save() seja síncrono ou assíncrono
        try:
            sucesso = bot_config.save("guild_configs")
            if asyncio.iscoroutine(sucesso):
                sucesso = await sucesso
        except Exception as e:
            logger.error(f"Erro ao salvar config: {e}")
            sucesso = False

        if sucesso:
            await interaction.response.send_message(
                f"✅ **Modelo atualizado com sucesso!**\n"
                f"🧠 Novo modelo definido para: `{model_name}`",
                ephemeral=True
            )
        else:
            await interaction.response.send_message("❌ Houve um erro ao salvar a configuração.", ephemeral=True)

    @ai_group.command(name="img", description="Envie uma imagem para a IA analisar.")
    async def ai_img(self, interaction: discord.Interaction, img: discord.Attachment):
        """Comando específico para análise de imagem."""
        await interaction.response.defer(thinking=True)
        await self._gerar_resposta(
            interaction.guild_id,
            interaction.channel_id,
            None,  # Sem texto
            img,
            interaction.followup.send
        )

    @ai_img.error
    async def ai_img_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        await self._handle_slash_error(interaction, error)

    @ai_config.error
    async def ai_config_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        await self._handle_slash_error(interaction, error)

    async def _handle_slash_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        """Handler genérico para erros de comandos slash."""
        guild_id_str = str(interaction.guild_id) if interaction.guild_id else "dm"
        guild_data = self._get_guild_data(guild_id_str)
        locale = guild_data["locale"]

        if isinstance(error, app_commands.CommandOnCooldown):
            msg = self._get_translation(locale, "messages", "cooldown", retry_after=f"{error.retry_after:.1f}")
        else:
            logger.error(f"Erro no comando slash: {error}")
            msg = self._get_translation(locale, "messages", "unexpected_error")

        try:
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
        except discord.InteractionResponded:
            try:
                await interaction.followup.send(msg, ephemeral=True)
            except discord.HTTPException:
                logger.error("Não foi possível enviar mensagem de erro ao usuário.")
        except discord.HTTPException:
            logger.error("Falha ao enviar mensagem de erro.")

    # =================================================================
    #                        COMANDOS DA IA
    # =================================================================
    @commands.command(name="ai")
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
        await self._handle_slash_error(interaction, error)

async def setup(bot):
    await bot.add_cog(ChatAI(bot))