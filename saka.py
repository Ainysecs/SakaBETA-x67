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

# Configura o sistema de logs global
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('saka.core')

# Força a saída do console para UTF-8 (Previne crash com caracteres especiais em logs)
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

load_dotenv()

# Configuração de Intents
intents = discord.Intents.default()
intents.message_content = True
# intents.members = True # Descomente se o Saka precisar rastrear quem entra/sai ou dar cargos automáticos

class SakaBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=commands.when_mentioned_or("!"),
            intents=intents,
            help_command=None
        )
        # Anexa a instância global de configurações diretamente no bot
        self.config = bot_config

    async def setup_hook(self):
        # Loga a quantidade de configurações encontradas
        chaves = len(self.config.get_all())
        logger.info(f"⚙️ Configurações prontas! {chaves} chaves carregadas.")

        # Inicia o escaneamento e carregamento dinâmico dos módulos (Cogs)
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
                # exc_info=True mostra a linha exata do erro no Cog
                logger.error(f"❌ Falha crítica ao carregar {cog_path}: {e}", exc_info=True)
        
        # Sincroniza comandos Slash (app_commands) com o Discord
        try:
            logger.info("🔄 Sincronizando comandos Slash...")
            synced = await self.tree.sync()
            logger.info(f"🌐 {len(synced)} comandos Slash sincronizados com sucesso.")
        except Exception as e:
            logger.error(f"❌ Erro ao sincronizar Slash Commands: {e}")

    async def on_ready(self):
        logger.info(f"🚀 {self.user.name} is now ONLINE! 💅")
        
        # Dica de integração: Você poderia puxar essa frase do seu bot_config!
        # ex: status_texto = self.config.get("geral_status", "Julgando plebeus no SEO 💅")
        atividade = discord.Game(name="Julgando plebeus no SEO 💅")
        
        await self.change_presence(status=discord.Status.online, activity=atividade)

def main():
    # Gerenciamento inteligente de ambiente
    if os.getenv("RENDER"):
        try:
            keep_alive()
            logger.info("🌐 Ambiente de produção detectado no Render. keep_alive ativado.")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao iniciar o servidor keep_alive: {e}")
    else:
        logger.info("💻 Ambiente local detectado. keep_alive ignorado.")

    bot = SakaBot()
    token = os.getenv('DISCORD_TOKEN')

    if not token:
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado no .env")
        sys.exit(1) # Força a parada do processo retornando um código de erro para o SO

    # Inicia o bot desativando o handler de log padrão do discord.py
    bot.run(token, log_handler=None)

if __name__ == "__main__":
    main()