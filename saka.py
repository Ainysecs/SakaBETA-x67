import asyncio
import io
import logging
import os
import sys
from pathlib import Path
from typing import Any

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

# Importação da CLASSE, não da instância global (Injeção de Dependência)
from config.config import BotConfig
from keep_alive import keep_alive

discord.utils.setup_logging(level=logging.INFO, root=True)
logger = logging.getLogger('saka.core')

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
load_dotenv()


class SakaBot(commands.Bot):
    def __init__(self, config: BotConfig) -> None:
        # A configuração agora pertence à instância do bot
        self.config: BotConfig = config
        
        super().__init__(
            command_prefix=self._get_prefix, # Encapsulado
            intents=self._setup_intents(),   # Encapsulado
            help_command=None
        )

        self.versao_bot: str = self.config.get("version.version_bot", "vDesconhecida")
        self.versao_config: str = self.config.get("version.version_config", "vDesconhecida")
        self.versao: str = self.versao_bot

        self.idioma_base: str = self.config.get("config_geral.idioma_padrao", "pt_br")
        self.idiomas_servidores: dict[int, str] = {} 

        self.web_session: aiohttp.ClientSession | None = None
        self.planilhas: Any | None = None

    # =================================================================
    #                         CONFIGURAÇÕES BASE
    # =================================================================
    @staticmethod
    def _setup_intents() -> discord.Intents:
        intents = discord.Intents.default()
        intents.message_content = True
        # intents.members = True # para o futuro
        return intents

    async def _get_prefix(self, bot: commands.Bot, message: discord.Message) -> list[str] | str:
        if not message.guild:
            return "!"

        prefixo_padrao = self.config.get("config_geral.prefixo", "!")
        prefixo_da_guild = self.config.get(f"prefixos.{message.guild.id}", prefixo_padrao)

        return commands.when_mentioned_or(prefixo_da_guild)(bot, message)

    # =================================================================
    #                         CHECKS & EVENTOS
    # =================================================================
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

    # =================================================================
    #                         MOTOR DE INICIALIZAÇÃO
    # =================================================================
    async def setup_hook(self) -> None:
        logger.info(f"⚙️ Iniciando a Saka {self.versao} (CoreGear {self.versao_config})...")

        self.web_session = aiohttp.ClientSession()
        logger.info("🌐 Sessão web global iniciada.")

        # Atrelando os checks isolados à árvore (sem criar closures pesadas)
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
        logger.info("🛑 Desligando bot e limpando conexões globais...")

        if self.web_session and not self.web_session.closed:
            await self.web_session.close()

        await super().close()


# =================================================================
#                            ENTRY POINT
# =================================================================
async def run_bot() -> None:
    if os.getenv("RENDER"):
        try:
            keep_alive()
            logger.info("🌐 Ambiente de produção detectado. Keep_alive ativado.")
        except Exception as e:
            logger.error("❌ Erro crítico ao iniciar o servidor keep_alive:", exc_info=e)
    else:
        logger.info("💻 Ambiente local detectado. Keep_alive ignorado.")

    # 1. Injetamos a dependência da configuração ANTES de ligar o bot
    logger.info("⚙️ Lendo configurações no disco...")
    config_instance = BotConfig()

    # 2. Passamos a configuração limpa para a classe do bot
    bot = SakaBot(config=config_instance)
    token = os.getenv('DISCORD_TOKEN')

    if not token:
        logger.critical("❌ Falha de Autenticação: DISCORD_TOKEN não encontrado.")
        sys.exit(1)

    async with bot:
        await bot.start(token)

def main() -> None:
    if sys.platform != 'win32':
        try:
            import uvloop
            # Padrão nativo e otimizado para as versões modernas do Python
            asyncio.run(run_bot(), loop_factory=uvloop.new_event_loop)
        except ImportError:
            asyncio.run(run_bot())
    else:
        asyncio.run(run_bot())

if __name__ == "__main__":
    main()
