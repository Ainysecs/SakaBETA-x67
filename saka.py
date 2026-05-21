import os
import logging
import discord
import sys
import io
from pathlib import Path
from discord.ext import commands
from dotenv import load_dotenv
from keep_alive import keep_alive

# Força UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Configuração de Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('saka.core')

load_dotenv()

# Intents (O que o bot tem permissão de ver/fazer)
intents = discord.Intents.default()
intents.message_content = True # <--- Isso aqui já estava certo e é o que permite ler o "!"

class SakaBot(commands.Bot):
    def __init__(self):
        super().__init__(
            # === MUDANÇA AQUI ===
            # Agora ela aceita tanto menção quanto o prefixo "!"
            command_prefix=commands.when_mentioned_or("!"),
            intents=intents,
            help_command=None
        )

    async def setup_hook(self):
        logger.info("📂 Escaneando diretório 'cogs'...")
        cogs_dir = Path("./cogs")
        cogs_dir.mkdir(exist_ok=True)

        # Carrega todas as Cogs
        for py_file in cogs_dir.rglob("*.py"):
            if py_file.name.startswith("__"): continue

            cog_path = py_file.with_suffix("").as_posix().replace("/", ".")
            try:
                await self.load_extension(cog_path)
                logger.info(f"✅ Módulo carregado: {cog_path}")
            except Exception as e:
                logger.error(f"❌ Falha crítica ao carregar {cog_path}: {e}")

        # === SINCRONIZAÇÃO GLOBAL AUTOMÁTICA ===
        logger.info("🔄 Sincronizando comandos Slash com o Discord...")
        try:
            synced = await self.tree.sync()
            logger.info(f"✅ {len(synced)} comandos Slash (/) sincronizados globalmente!")
        except Exception as e:
            logger.error(f"❌ Erro ao sincronizar comandos Slash: {e}")

    async def on_ready(self):
        logger.info(f"🚀 {self.user.name} is now ONLINE! 💅")

        # === STATUS DA SAKA ===
        # Adiciona uma atividade customizada para ela ficar com status no Discord
        atividade = discord.Game(name="Julgando plebeus no SEO 💅")
        await self.change_presence(status=discord.Status.online, activity=atividade)


def main():
    if os.getenv("RENDER"):
        try:
            keep_alive()
            logger.info("🌐 Ambiente de produção (Render) detectado. keep_alive ativado.")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao iniciar o servidor keep_alive: {e}")
    else:
        logger.info("💻 Ambiente local detectado. keep_alive ignorado para poupar recursos.")

    bot = SakaBot()
    token = os.getenv('DISCORD_TOKEN')

    if not token:
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado no .env")
        return

    # Inicia o bot
    bot.run(token, log_handler=None)

if __name__ == "__main__":
    main()
