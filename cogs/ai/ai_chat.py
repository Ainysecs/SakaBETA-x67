import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os
import json
import logging
import traceback
import asyncio
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Constantes globais
MAX_IMAGE_SIZE_BYTES = 8 * 1024 * 1024  # 8MB
MAX_DISCORD_MSG_LEN = 1950

class ChatAI(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

        # Inicializa o cliente da API
        api_key = os.getenv("AI_API_KEY")
        if not api_key:
            logger.warning("Variável 'AI_API_KEY' não encontrada. A IA não vai funcionar.")
        self.client = genai.Client(api_key=api_key) if api_key else None

        canal_id = os.getenv("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

        # Caminhos e configurações
        self.config_path = Path.cwd() / "config" / "guild_configs.json"
        self.guild_configs: Dict[str, dict] = self._carregar_todas_configs_sync()

        # Cache
        self.locales_cache: Dict[str, dict] = {}
        self._precarregar_locales_sync()

    # =================================================================
    # PERSISTÊNCIA DE CONFIGURAÇÕES POR SERVIDOR
    # =================================================================
    def _carregar_todas_configs_sync(self) -> dict:
        """Carrega o arquivo de configuração dos servidores (Rodado apenas no startup)."""
        if self.config_path.exists():
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Erro ao ler {self.config_path}: {e}")
        return {}

    def _salvar_configs_sync(self):
        """Salva as configurações atuais no arquivo JSON de forma síncrona."""
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.guild_configs, f, indent=4, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Erro ao salvar {self.config_path}: {e}")

    def _get_guild_data(self, guild_id: str) -> dict:
        """Retorna as configs de um servidor ou os defaults."""
        return self.guild_configs.get(
            guild_id, 
            {
                "locale": os.getenv("BOT_DEFAULT_LOCALE", "pt_br").lower(),
                "model_name": os.getenv("AI_MODEL_NAME", "gemini-2.5-flash")
            }
        )

    # =================================================================
    # GERENCIAMENTO E CACHE DE LOCALES
    # =================================================================
    def _precarregar_locales_sync(self):
        """Varre a pasta de locales e carrega na memória (Rodado apenas no startup)."""
        base_locales_dir = Path.cwd() / "config" / "locales"
        if not base_locales_dir.exists():
            return

        for locale_dir in base_locales_dir.iterdir():
            if not locale_dir.is_dir():
                continue

            locale_name = locale_dir.name.lower()
            ai_dir = locale_dir / "ai"
            
            config_ai = {"messages": {}, "prompts": {}, "limits": {"max_image_size_bytes": MAX_IMAGE_SIZE_BYTES}}
            persona = ""

            # Carrega JSON
            caminho_json = ai_dir / "config_ai.json"
            if caminho_json.exists():
                try:
                    with open(caminho_json, "r", encoding="utf-8") as f:
                        config_ai = json.load(f)
                except Exception as e:
                    logger.error(f"Erro ao carregar json de {locale_name}: {e}")

            # Carrega Persona
            caminho_txt = ai_dir / "saka_persona.txt"
            if caminho_txt.exists():
                try:
                    with open(caminho_txt, "r", encoding="utf-8") as f:
                        persona = f.read()
                except Exception as e:
                    logger.error(f"Erro ao carregar persona de {locale_name}: {e}")

            self.locales_cache[locale_name] = {
                "config": config_ai,
                "persona": persona
            }

    def _get_translation(self, locale: str, section: str, key: str, **kwargs) -> str:
        """Busca dinamicamente uma mensagem."""
        locale_data = self.locales_cache.get(locale, {})
        text = locale_data.get("config", {}).get(section, {}).get(key, f"[Missing: {section}.{key} for {locale}]")
        return text.format(**kwargs) if kwargs else text

    # =================================================================
    # UTILITÁRIOS
    # =================================================================
    def _chunk_text(self, text: str, max_length: int) -> list[str]:
        """Quebra textos longos de forma inteligente (sem cortar palavras no meio)."""
        chunks = []
        while len(text) > max_length:
            # Tenta cortar na última quebra de linha antes do limite
            split_index = text.rfind('\n', 0, max_length)
            if split_index == -1:
                # Se não tiver quebra de linha, tenta no último espaço
                split_index = text.rfind(' ', 0, max_length)
                if split_index == -1:
                    # Se for uma palavra gigante, corta bruto
                    split_index = max_length
            
            chunks.append(text[:split_index])
            text = text[split_index:].lstrip()
            
        if text:
            chunks.append(text)
        return chunks

    # =================================================================
    # MOTOR PRINCIPAL DA IA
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

        locale_data = self.locales_cache.get(current_locale, {"config": {}})
        limits = locale_data.get("config", {}).get("limits", {"max_image_size_bytes": MAX_IMAGE_SIZE_BYTES})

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

            # Injeção de Contexto
            avatar_url = self.bot.user.display_avatar.url if self.bot.user and self.bot.user.display_avatar else "Nenhuma URL"
            desc_foto = locale_data.get("config", {}).get("bot_avatar_desc", "")

            instrucao_dinamica = locale_data.get("persona", "")
            template_injecao = prompt("system_injection_template", avatar_url=avatar_url, desc_foto=desc_foto)
            
            if template_injecao and not template_injecao.startswith("[Missing"):
                instrucao_dinamica += template_injecao

            api_config = types.GenerateContentConfig(system_instruction=instrucao_dinamica)

            response = await self.client.aio.models.generate_content(
                model=current_model,
                contents=conteudo_para_enviar,
                config=api_config
            )

            texto_resposta = response.text if response.text else msg("ignored")
            tamanho_maximo = limits.get("max_message_length", MAX_DISCORD_MSG_LEN)

            # Usando o Smart Chunker
            if len(texto_resposta) > tamanho_maximo:
                chunks = self._chunk_text(texto_resposta, tamanho_maximo)
                for chunk in chunks:
                    await enviar_mensagem_func(chunk)
            else:
                await enviar_mensagem_func(texto_resposta)

        except Exception as e:
            # Segurança: Loga o erro real no console, mas manda genérico para o user.
            logger.error(f"Erro ao gerar resposta da API: {e}\n{traceback.format_exc()}")
            # Em produção, você pode remover `error=str(e)` para não vazar a Exceção pura.
            await enviar_mensagem_func(msg("unexpected_error")) 

    # =================================================================
    # COMANDOS DE CONFIGURAÇÃO VIA SLASH
    # =================================================================
    @app_commands.command(name="ai_config", description="Altera as configurações locais da Inteligência Artificial.")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.choices(
        locale=[
            app_commands.Choice(name="Português (pt_br)", value="pt_br"),
            app_commands.Choice(name="English (en_us)", value="en_us")
        ],
        model_name=[
            app_commands.Choice(name="Gemini 2.5 Flash (Padrão)", value="gemini-2.5-flash"),
            app_commands.Choice(name="Gemini 2.5 Pro (Avançado)", value="gemini-2.5-pro")
        ]
    )
    async def ai_config(self, interaction: discord.Interaction, locale: str = None, model_name: str = None):
        guild_id_str = str(interaction.guild_id)
        config_atual = self._get_guild_data(guild_id_str)

        if not locale and not model_name:
            await interaction.response.send_message(
                f"🔧 **Configurações Atuais:**\n"
                f"🌐 Idioma: `{config_atual['locale']}`\n"
                f"🧠 Modelo: `{config_atual['model_name']}`", 
                ephemeral=True
            )
            return

        if locale:
            config_atual["locale"] = locale.lower()
        if model_name:
            config_atual["model_name"] = model_name

        self.guild_configs[guild_id_str] = config_atual
        
        # Desvia o salvamento de disco para uma thread separada para não travar o bot
        await asyncio.to_thread(self._salvar_configs_sync)

        await interaction.response.send_message(
            f"✅ **Configurações atualizadas com sucesso!**\n"
            f"🌐 Idioma definido para: `{config_atual['locale']}`\n"
            f"🧠 Modelo definido para: `{config_atual['model_name']}`", 
            ephemeral=True
        )

    # =================================================================
    # COMANDOS DA IA
    # =================================================================
    @commands.command(name="ai", aliases=["ia"])
    @commands.cooldown(1, 30.0, commands.BucketType.user)
    async def prefix_ai(self, ctx: commands.Context, *, ask: str = None):
        img = ctx.message.attachments[0] if ctx.message.attachments else None
        async with ctx.typing():
            await self._gerar_resposta(ctx.guild.id if ctx.guild else None, ctx.channel.id, ask, img, ctx.reply)

    @prefix_ai.error
    async def prefix_ai_error(self, ctx: commands.Context, error):
        if isinstance(error, commands.CommandOnCooldown):
            guild_id = ctx.guild.id if ctx.guild else None
            guild_data = self._get_guild_data(str(guild_id) if guild_id else "dm")
            msg_cooldown = self._get_translation(guild_data["locale"], "messages", "cooldown", retry_after=f"{error.retry_after:.1f}")
            await ctx.reply(msg_cooldown)

    @app_commands.command(name="ai", description="Converse com a IA. Envie texto, imagem, ou os dois!")
    @app_commands.guild_only()
    @app_commands.checks.cooldown(1, 30.0, key=lambda i: i.user.id)
    async def slash_ai(self, interaction: discord.Interaction, ask: str = None, img: discord.Attachment = None):
        await interaction.response.defer(thinking=True)
        await self._gerar_resposta(interaction.guild_id, interaction.channel_id, ask, img, interaction.followup.send)

    @slash_ai.error
    async def slash_ai_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        guild_id = interaction.guild_id
        guild_data = self._get_guild_data(str(guild_id) if guild_id else "dm")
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
