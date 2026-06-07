import asyncio
import logging
import os
import signal
import sys
import warnings
from pathlib import Path

import aiohttp
import discord
import gspread
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from config.config import BotConfig, bot_config
from keep_alive import keep_alive

warnings.filterwarnings("ignore", category=DeprecationWarning, module="asyncio")
warnings.filterwarnings("ignore", category=DeprecationWarning, module="uvloop")

try:
    import sentry_sdk
    SENTRY_AVAILABLE = True
except ImportError:
    SENTRY_AVAILABLE = False

load_dotenv()

logger = logging.getLogger('saka.core')

class SakaBot(commands.Bot):
    def __init__(self, config: BotConfig) -> None:
        self.config: BotConfig = config

        super().__init__(
            command_prefix=self._get_prefix,
            intents=self._setup_intents(),
            help_command=None
        )

        self.versao_bot: str = self.config.get("version.version_bot", "vDesconhecida")
        self.versao_config: str = self.config.get("version.version_config", "vDesconhecida")
        self.versao: str = self.versao_bot

        self.idioma_base: str = self.config.get("config_geral.idioma_padrao", "pt_br")
        self.idiomas_servidores: dict[int, str] = {} 

        self.web_session: aiohttp.ClientSession | None = None
        self.planilhas: gspread.Client | None = None

    @staticmethod
    def _setup_intents() -> discord.Intents:
        intents = discord.Intents.default()
        intents.message_content = True
        return intents

    async def _get_prefix(self, bot: commands.Bot, message: discord.Message) -> list[str] | str:
        if not message.guild:
            return "!"

        prefixo_padrao = self.config.get("config_geral.prefixo", "!")
        prefixo_da_guild = self.config.get(f"prefixos.{message.guild.id}", prefixo_padrao)
        return commands.when_mentioned_or(prefixo_da_guild)(bot, message)

    async def _bloquear_dms_prefixo(self, ctx: commands.Context) -> bool:
        return ctx.guild is not None

    async def _bloquear_dms_slash(self, interaction: discord.Interaction) -> bool:
        if interaction.guild is None:
            raise app_commands.NoPrivateMessage()
        return True

    async def _on_tree_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        if isinstance(error, app_commands.NoPrivateMessage):
            mensagem = "💅 Comandos na DM? Não me misturo com plebeus em segredo. Use-me em um servidor!"
            if not interaction.response.is_done():
                await interaction.response.send_message(mensagem, ephemeral=True)
            else:
                await interaction.followup.send(mensagem, ephemeral=True)
            return

        logger.error(f"❌ Erro não tratado na árvore de comandos: {error}", exc_info=error)

        if SENTRY_AVAILABLE and os.getenv("SENTRY_DSN"):
            sentry_sdk.capture_exception(error)

    async def setup_hook(self) -> None:
        logger.info(f"⚙️ Iniciando a Saka {self.versao} (CoreGear {self.versao_config})...")

        self.config.start_watchdog()

        self.web_session = aiohttp.ClientSession()
        logger.info("🌐 Sessão web global iniciada.")

        logger.info("📊 Conectando ao Google Sheets...")
        try:
            caminho_credenciais = os.getenv("GOOGLE_SHEETS_JSON", "service_account.json")
            if Path(caminho_credenciais).exists():
                self.planilhas = gspread.service_account(filename=caminho_credenciais)
                logger.info("✅ Conexão com Google Sheets estabelecida com sucesso!")
            else:
                logger.warning(f"⚠️ Arquivo '{caminho_credenciais}' não encontrado. gspread não iniciado.")
        except Exception as e:
            logger.error("❌ Falha ao iniciar o gspread (Google Sheets):", exc_info=e)

        self.add_check(self._bloquear_dms_prefixo)
        self.tree.interaction_check = self._bloquear_dms_slash
        self.tree.on_error = self._on_tree_error

        logger.info("📂 Carregando Cogs...")
        cogs_dir = Path("cogs")
        cogs_dir.mkdir(exist_ok=True)

        for py_file in cogs_dir.rglob("*.py"):
            if py_file.name.startswith("_"): 
                continue

            cog_path = ".".join(py_file.with_suffix("").parts)
            try:
                await self.load_extension(cog_path)
                logger.info(f"✅ Módulo carregado: {cog_path}")
            except Exception as e:
                logger.error(f"❌ Falha crítica ao carregar {cog_path}:", exc_info=e)

    async def on_ready(self) -> None:
        loop_name = asyncio.get_running_loop().__class__.__name__
        if "uvloop" in loop_name.lower():
            logger.info("⚡ Bot rodando com uvloop! Máxima performance ativada.")

        logger.info(f"🚀 {self.user.name} ({self.versao}) está ONLINE! 💅")

        texto_status = self.config.get("config_geral.status_texto", f"Julgando plebeus na {self.versao} 💅")
        atividade = discord.Game(name=texto_status)
        await self.change_presence(status=discord.Status.online, activity=atividade)

    async def close(self) -> None:
        logger.info("🛑 Iniciando desligamento elegante (Graceful Shutdown)...")

        if self.web_session and not self.web_session.closed:
            await self.web_session.close()
            logger.info("🌐 Sessão web encerrada.")

        if hasattr(self, 'config'):
            if hasattr(self.config, 'stop_watchdog'):
                self.config.stop_watchdog()

            logger.info("💾 Salvando configurações pendentes...")
            await self.config.save_all()

        logger.info("💤 Bot desligado com sucesso. Indo de base...")
        await super().close()
        
        os._exit(0)


# =================================================================
#                     ENTRY POINT
# =================================================================
async def run_bot() -> None:
    discord.utils.setup_logging(level=logging.INFO, root=True)
    sentry_dsn = os.getenv("SENTRY_DSN")
    if SENTRY_AVAILABLE and sentry_dsn:
        sentry_sdk.init(
            dsn=sentry_dsn,
            traces_sample_rate=1.0,
            profiles_sample_rate=1.0,
        )
        logger.info("🛡️ Sentry ativado! Vigiando erros críticos na nuvem.")

    if os.getenv("RENDER"):
        try:
            keep_alive()
            logger.info("🌐 Ambiente de produção detectado. Keep_alive ativado.")
        except Exception as e:
            logger.error("❌ Erro crítico ao iniciar o servidor keep_alive:", exc_info=e)

    logger.info("⚙️ Conectando com a configuração central...")

    bot = SakaBot(config=bot_config)

    token = os.getenv('DISCORD_TOKEN')
    if not token:
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado.")
        sys.exit(1)

    loop = asyncio.get_running_loop()
    if sys.platform != 'win32':
        shutdown_tasks = set()

        def iniciar_desligamento():
            task = asyncio.create_task(bot.close())
            shutdown_tasks.add(task)
            task.add_done_callback(shutdown_tasks.discard)

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, iniciar_desligamento)

    async with bot:
        await bot.start(token)

def main() -> None:
    if sys.platform != 'win32':
        try:
            import uvloop
            asyncio.run(run_bot(), loop_factory=uvloop.new_event_loop)
        except ImportError:
            asyncio.run(run_bot())
    else:
        asyncio.run(run_bot())

if __name__ == "__main__":
    main()