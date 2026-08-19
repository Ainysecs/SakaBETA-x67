import asyncio
import logging
import os
import sys
from pathlib import Path
import aiohttp
import discord
import gspread
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

from config.config import BotConfig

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

        # Carrega valores iniciais
        self._load_config_values()

        super().__init__(
            command_prefix=self._get_prefix,
            intents=self._setup_intents(),
            help_command=None
        )

        self.web_session: aiohttp.ClientSession | None = None
        self.planilhas: gspread.Client | None = None

        # Reage a mudanças na configuração em tempo real
        self.config.subscribe(self._on_config_change)

    # ------------------------------------------------------------------
    # Configuração dinâmica
    # ------------------------------------------------------------------
    def _load_config_values(self) -> None:
        """Atualiza os atributos do bot com base na configuração atual."""
        self.versao_bot = self.config.get("version.version_bot", "v???")
        self.versao_config = self.config.get("version.version_config", "v???")
        self.versao = self.versao_bot
        self.idioma_base = self.config.get("config_geral.idioma_padrao", "pt_br")
        self.prefixo_padrao = self.config.get("config_geral.prefixo", "!")
        self.status_texto = self.config.get("config_geral.status_texto", f"Julgando plebeus na {self.versao} 💅")

    def _on_config_change(self, dot_key: str, value) -> None:
        """Callback chamado quando uma configuração é alterada."""
        if dot_key.startswith("version.") or dot_key.startswith("config_geral."):
            logger.info("Configuração alterada: %s. Atualizando atributos...", dot_key)
            self._load_config_values()
            # Atualiza presença se o status mudou
            if dot_key == "config_geral.status_texto":
                asyncio.create_task(self._update_presence())

    async def _update_presence(self) -> None:
        """Atualiza o status do bot com base no novo texto."""
        atividade = discord.Game(name=self.status_texto)
        await self.change_presence(activity=atividade)

    # ------------------------------------------------------------------
    # Intents e prefixo
    # ------------------------------------------------------------------
    @staticmethod
    def _setup_intents() -> discord.Intents:
        intents = discord.Intents.default()
        intents.message_content = True
        return intents

    async def _get_prefix(self, bot: commands.Bot, message: discord.Message) -> list[str] | str:
        if not message.guild:
            return self.prefixo_padrao
        prefixo_da_guild = self.config.get(f"prefixos.{message.guild.id}", self.prefixo_padrao)
        return commands.when_mentioned_or(prefixo_da_guild)(bot, message)

    # ------------------------------------------------------------------
    # Checks e tratamento de erros
    # ------------------------------------------------------------------
    async def _bloquear_dms_prefixo(self, ctx: commands.Context) -> bool:
        return ctx.guild is not None

    async def _bloquear_dms_slash(self, interaction: discord.Interaction) -> bool:
        if interaction.guild is None:
            raise app_commands.NoPrivateMessage()
        return True

    async def _on_tree_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        if isinstance(error, app_commands.NoPrivateMessage):
            mensagem = self.config.get_locale("erros.no_dm", default={
                "pt_br": "💅 Comandos na DM? Não me misturo com plebeus em segredo. Use-me em um servidor!",
            }).get(self.idioma_base, "Use-me em um servidor!")
            if not interaction.response.is_done():
                await interaction.response.send_message(mensagem, ephemeral=True)
            else:
                await interaction.followup.send(mensagem, ephemeral=True)
            return

        logger.error("Erro não tratado na árvore de comandos: %s", error, exc_info=error)
        if SENTRY_AVAILABLE and os.getenv("SENTRY_DSN"):
            sentry_sdk.capture_exception(error)

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------
    async def setup_hook(self) -> None:
        logger.info("Iniciando Saka %s (Config %s)...", self.versao, self.versao_config)
        self.config.start_watchdog()
        self.web_session = aiohttp.ClientSession()
        logger.info("Sessão web global iniciada.")

        self.add_check(self._bloquear_dms_prefixo)
        self.tree.interaction_check = self._bloquear_dms_slash
        self.tree.on_error = self._on_tree_error

        logger.info("Carregando cogs...")
        cogs_dir = Path("cogs")
        cogs_dir.mkdir(exist_ok=True)

        for py_file in cogs_dir.rglob("*.py"):
            if py_file.name.startswith("_"):
                continue
            cog_path = ".".join(py_file.with_suffix("").parts)
            try:
                await self.load_extension(cog_path)
                logger.info("Cog carregado: %s", cog_path)
            except Exception as e:
                logger.error("Falha ao carregar %s: %s", cog_path, e, exc_info=True)

    async def on_ready(self) -> None:
        loop_name = asyncio.get_running_loop().__class__.__name__
        if "uvloop" in loop_name.lower():
            logger.info("Bot rodando com uvloop!")
        logger.info("%s (%s) está online!", self.user.name, self.versao)
        await self._update_presence()

    async def close(self) -> None:
        logger.info("Iniciando desligamento elegante...")
        if self.web_session and not self.web_session.closed:
            await self.web_session.close()
            logger.info("Sessão web encerrada.")

        # Para o watchdog antes de salvar para evitar conflitos
        if hasattr(self.config, 'stop_watchdog'):
            self.config.stop_watchdog()

        logger.info("Salvando configurações pendentes...")
        await self.config.save_all()

        logger.info("Bot desligado com sucesso.")
        await super().close()


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
async def run_bot() -> None:
    discord.utils.setup_logging(level=logging.INFO, root=True)

    sentry_dsn = os.getenv("SENTRY_DSN")
    if SENTRY_AVAILABLE and sentry_dsn:
        sentry_sdk.init(
            dsn=sentry_dsn,
            traces_sample_rate=1.0,
            profiles_sample_rate=1.0,
        )
        logger.info("Sentry ativado.")

    if os.getenv("RENDER"):
        try:
            from keep_alive import keep_alive
            keep_alive()
            logger.info("Ambiente de produção detectado. Keep_alive ativado.")
        except Exception as e:
            logger.error("Erro ao iniciar keep_alive: %s", e, exc_info=True)

    # Instancia a configuração localmente (evita estado global)
    config = BotConfig()  # pode passar caminho se quiser: BotConfig("./config")
    bot = SakaBot(config=config)

    token = os.getenv('DISCORD_TOKEN')
    if not token:
        logger.critical("DISCORD_TOKEN não encontrado.")
        sys.exit(1)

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