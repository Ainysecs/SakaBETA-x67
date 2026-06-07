import asyncio
import io
import logging
import os
import signal
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

# Importação da CLASSE (Injeção de Dependência)
from config.config import BotConfig
from keep_alive import keep_alive

# Integração Opcional de Telemetria (Sentry)
try:
    import sentry_sdk
    SENTRY_AVAILABLE = True
except ImportError:
    SENTRY_AVAILABLE = False

load_dotenv()
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# =================================================================
#                     SISTEMA DE LOGS ROTATIVOS
# =================================================================
# Cria a pasta de logs se não existir
Path("logs").mkdir(exist_ok=True)

# Formatador padrão do log
log_formatter = logging.Formatter('%(asctime)s %(levelname)-8s %(name)s: %(message)s', '%Y-%m-%d %H:%M:%S')

# Handler 1: Salva no disco (Máx 5MB por arquivo, mantém os últimos 5)
file_handler = RotatingFileHandler('logs/saka.log', maxBytes=5 * 1024 * 1024, backupCount=5, encoding='utf-8')
file_handler.setFormatter(log_formatter)

# Handler 2: Imprime no console (Para o Docker visualizar)
console_handler = logging.StreamHandler(sys.stdout)
console_handler.setFormatter(log_formatter)

# Configura o logger raiz
root_logger = logging.getLogger()
root_logger.setLevel(logging.INFO)
root_logger.addHandler(file_handler)
root_logger.addHandler(console_handler)

# Substitui o setup padrão do discord.py pelo nosso rotativo
discord.utils.setup_logging(handler=console_handler, level=logging.INFO, root=False)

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
        self.planilhas: Any | None = None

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
        
        # Envia o erro para o Sentry (se estiver configurado)
        if SENTRY_AVAILABLE and os.getenv("SENTRY_DSN"):
            sentry_sdk.capture_exception(error)

    async def setup_hook(self) -> None:
        logger.info(f"⚙️ Iniciando a Saka {self.versao} (CoreGear {self.versao_config})...")

        self.config.start_watchdog()

        self.web_session = aiohttp.ClientSession()
        logger.info("🌐 Sessão web global iniciada.")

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
        # Aqui é onde a mágica do Graceful Shutdown acontece
        logger.info("🛑 Iniciando desligamento elegante (Graceful Shutdown)...")
        
        # Fecha sessão da web
        if self.web_session and not self.web_session.closed:
            await self.web_session.close()
            logger.info("🌐 Sessão web encerrada.")

        # Salva todos os locks pendentes no config.py antes de morrer
        if hasattr(self, 'config'):
            logger.info("💾 Salvando configurações pendentes...")
            await self.config.save_all()

        logger.info("💤 Bot desligado com sucesso.")
        await super().close()


# =================================================================
#                            ENTRY POINT
# =================================================================
async def run_bot() -> None:
    # --- 1. Inicializa Sentry (Telemetria) ---
    sentry_dsn = os.getenv("SENTRY_DSN")
    if SENTRY_AVAILABLE and sentry_dsn:
        sentry_sdk.init(
            dsn=sentry_dsn,
            traces_sample_rate=1.0,
            profiles_sample_rate=1.0,
        )
        logger.info("🛡️ Sentry ativado! Vigiando erros críticos na nuvem.")

    # --- 2. Keep Alive ---
    if os.getenv("RENDER"):
        try:
            keep_alive()
            logger.info("🌐 Ambiente de produção detectado. Keep_alive ativado.")
        except Exception as e:
            logger.error("❌ Erro crítico ao iniciar o servidor keep_alive:", exc_info=e)

    # --- 3. Instancia Config e Bot ---
    logger.info("⚙️ Lendo configurações no disco...")
    config_instance = BotConfig()
    bot = SakaBot(config=config_instance)
    
    token = os.getenv('DISCORD_TOKEN')
    if not token:
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado.")
        sys.exit(1)

    # --- 4. Configuração de Graceful Shutdown (Intercepta Docker SIGTERM) ---
    loop = asyncio.get_running_loop()
    if sys.platform != 'win32':
        # Intercepta os sinais do Linux/Docker para matar o bot educadamente
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(bot.close()))

    # --- 5. Roda o Bot ---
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
