import io
import logging
import os
import sys
from pathlib import Path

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

# Força a saída do console para UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

load_dotenv()

intents = discord.Intents.default()
intents.message_content = True
# intents.members = True # Rastreia quem entra/sai. Útil no futuro para logs de moderação.

class SakaBot(commands.Bot):
    def __init__(self):
        # 💡 Puxa o prefixo do config. Se não existir, usa "!"
        prefixo_atual = bot_config.get("config_geral.prefixo", "!")
        
        super().__init__(
            command_prefix=commands.when_mentioned_or(prefixo_atual),
            intents=intents,
            help_command=None
        )
        self.config = bot_config
        
        # 🏷️ SISTEMA DE VERSÃO (Lendo config/version.txt)
        # O config.py retorna .txt como lista de linhas. Pegamos a primeira [0]
        versao_txt = bot_config.get("version", ["vDesconhecida"])
        self.versao = versao_txt[0] if versao_txt else "vDesconhecida"
        
        # 🌎 PREPARAÇÃO 3.1: O IDIOMA GLOBAL DO BOT
        self.idioma_base = bot_config.get("config_geral.idioma_padrao", "pt_br")

    async def setup_hook(self):
        logger.info(f"⚙️ Configurações prontas. Iniciando Saka {self.versao} (v3.0 Core)...")

        logger.info("📂 Escaneando diretório 'cogs'...")
        cogs_dir = Path("cogs")
        cogs_dir.mkdir(exist_ok=True)

        for py_file in cogs_dir.rglob("*.py"):
            if py_file.name.startswith("__"): 
                continue

            cog_path = ".".join(py_file.with_suffix("").parts)
            try:
                await self.load_extension(cog_path)
                logger.info(f"✅ Módulo carregado: {cog_path}")
            except Exception as e:
                logger.error(f"❌ Falha crítica ao carregar {cog_path}: {e}", exc_info=True)
                
        # NOTA: A sincronização dos slash commands (await self.tree.sync()) deve
        # idealmente ser feita via comando (ex: /sync) para evitar punições de Rate Limit.

    async def on_ready(self):
        # 🚀 O Log agora exibe a versão exata do version.txt
        logger.info(f"🚀 {self.user.name} ({self.versao}) is now ONLINE! 💅")

        # 💡 Status dinâmico. Se não houver config, a versão aparece no status!
        texto_status = self.config.get("config_geral.status_texto", f"Julgando plebeus na {self.versao} 💅")
        atividade = discord.Game(name=texto_status)

        await self.change_presence(status=discord.Status.online, activity=atividade)

def main():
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
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado no .env")
        sys.exit(1)

    bot.run(token, log_handler=None)

if __name__ == "__main__":
    main()
