import asyncio
import io
import logging
import os
import sys
from pathlib import Path

import aiohttp
import discord
from discord.ext import commands
from dotenv import load_dotenv

from config.config import bot_config
from keep_alive import keep_alive

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('saka.core')

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
# intents.members = True # para o futuro

async def get_prefix(bot, message):
    if not message.guild:
        return "!"

    prefixo_padrao = bot.config.get("config_geral.prefixo", "!")
    prefixo_da_guild = bot.config.get(f"prefixos.{message.guild.id}", prefixo_padrao)

    return commands.when_mentioned_or(prefixo_da_guild)(bot, message)

class SakaBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=get_prefix,
            intents=intents,
            help_command=None
        )
        self.config = bot_config

        self.versao_bot = bot_config.get("version.version_bot", "vDesconhecida")
        self.versao_config = bot_config.get("version.version_config", "vDesconhecida")

        self.versao = self.versao_bot

        self.idioma_base = bot_config.get("config_geral.idioma_padrao", "pt_br")
        self.idiomas_servidores = {} 

        self.web_session = None
        self.planilhas = None

    async def setup_hook(self):
        logger.info(f"⚙️ Iniciando a Saka {self.versao} (CoreGear {self.versao_config})...")

        self.web_session = aiohttp.ClientSession()
        logger.info("🌐 Sessão web (aiohttp) global iniciada.")

        @self.check
        async def bloquear_dms_prefixo(ctx):
            return ctx.guild is not None

        async def bloquear_dms_slash(interaction: discord.Interaction):
            return interaction.guild is not None

        self.tree.interaction_check = bloquear_dms_slash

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
                logger.error(f"❌ Falha crítica ao carregar {cog_path}: {e}", exc_info=True)

    async def on_ready(self):
        loop_name = asyncio.get_running_loop().__class__.__name__
        if "uvloop" in loop_name.lower():
            logger.info("⚡ Bot rodando com uvloop! Máxima performance ativada.")

        logger.info(f"🚀 {self.user.name} ({self.versao}) is now ONLINE! 💅")

        texto_status = self.config.get("config_geral.status_texto", f"Julgando plebeus na {self.versao} 💅")
        atividade = discord.Game(name=texto_status)

        await self.change_presence(status=discord.Status.online, activity=atividade)

    async def close(self):
        logger.info("Desligando bot e limpando conexões...")

        if self.web_session and not self.web_session.closed:
            await self.web_session.close()

        await super().close()

async def run_bot():
    if os.getenv("RENDER"):
        try:
            keep_alive()
            logger.info("🌐 Ambiente de produção detectado. keep_alive ativado.")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao iniciar o servidor keep_alive: {e}")
    else:
        logger.info("💻 Ambiente local detectado. keep_alive ignorado.")

    bot = SakaBot()
    token = os.getenv('DISCORD_TOKEN')

    if not token:
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado.")
        sys.exit(1)

    async with bot:
        await bot.start(token)

def main():
    if sys.platform != 'win32':
        try:
            import uvloop
            # 🎯 CORREÇÃO APLICADA: new_event_loop em vez de EventLoop
            asyncio.run(run_bot(), loop_factory=uvloop.new_event_loop)
        except ImportError:
            asyncio.run(run_bot())
    else:
        asyncio.run(run_bot())

if __name__ == "__main__":
    main()
