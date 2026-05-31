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

if sys.platform != 'win32':
    try:
        import uvloop
        asyncio.set_event_loop_policy(uvloop.EventLoopPolicy())
    except ImportError:
        pass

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
# intents.members = True #para o futuro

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

        versao_txt = bot_config.get("version", ["vDesconhecida"])
        self.versao = versao_txt[0] if versao_txt else "vDesconhecida"

        # Cache (i18n)
        self.idioma_base = bot_config.get("config_geral.idioma_padrao", "pt_br")
        self.idiomas_servidores = {} 

        self.web_session = None
        self.planilhas = None

    async def setup_hook(self):
        logger.info(f"⚙️ Iniciando a Saka {self.versao} - (v3.0 CoreGear)...")

        self.web_session = aiohttp.ClientSession()
        logger.info("🌐 Sessão web (aiohttp) global iniciada.")

        @self.check
        async def bloquear_dms(ctx):
            if ctx.guild is None:
                # Retorna False silenciosamente. Se quiser avisar, descomente a linha abaixo:
                # await ctx.send("❌ Meus comandos só funcionam dentro de servidores!")
                return False
            return True

        logger.info("📂 Carregando Cogs...")
        cogs_dir = Path("cogs")
        cogs_dir.mkdir(exist_ok=True)

        for py_file in cogs_dir.rglob("*.py"):
            # 4. Ignora qualquer arquivo que comece com "_" (ex: __init__.py, _utils.py)
            if py_file.name.startswith("_"): 
                continue

            cog_path = ".".join(py_file.with_suffix("").parts)
            try:
                await self.load_extension(cog_path)
                logger.info(f"✅ Módulo carregado: {cog_path}")
            except Exception as e:
                logger.error(f"❌ Falha crítica ao carregar {cog_path}: {e}", exc_info=True)

    async def on_ready(self):
        if sys.platform != 'win32' and 'uvloop' in sys.modules:
            logger.info("⚡ Bot rodando com uvloop! Máxima performance ativada.")

        logger.info(f"🚀 {self.user.name} ({self.versao}) is now ONLINE! 💅")

        texto_status = self.config.get("config_geral.status_texto", f"Julgando plebeus na {self.versao} 💅")
        atividade = discord.Game(name=texto_status)

        await self.change_presence(status=discord.Status.online, activity=atividade)

    async def close(self):
        """Desligamento seguro: previne corrupção de dados e memory leaks."""
        logger.info("Desligando bot e limpando conexões...")

        if self.web_session and not self.web_session.closed:
            await self.web_session.close()

        # caso eu crie um cliente do gspread global, fechar aqui se ele suportar close()
        # if self.planilhas: await self.planilhas.close() 

        await super().close()

def main():
    if os.getenv("RENDER"):
        try:
            # Lembrete: Garanta que dentro de keep_alive() o servidor inicie em uma Thread (threading.Thread)!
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

    bot.run(token, log_handler=None)

if __name__ == "__main__":
    main()
