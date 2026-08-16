import logging
from typing import Literal
import discord
from discord import app_commands
from discord.ext import commands

from ..config import bot_config
logger = logging.getLogger('saka.cogs.admin')

# =================================================================
# TEXTOS PADRÃO
# =================================================================
DEFAULT_TEXTS = {
    "no_guild": "❌ Este comando só pode ser usado dentro de um servidor.",
    "local_success": "✨ Comandos globais copiados e sincronizados localmente: **{count}** comandos.",
    "global_success": "🌍 Sincronização global concluída: **{count}** comandos.",
    "global_note": "O Discord pode levar até 1 hora para propagar as alterações.",
    "clear_success": "🧹 Todos os comandos foram removidos do cache do Discord.",
    "clear_warning": "⚠️ Agora é necessário recarregar os comandos (`!reload all`) para reconstruir a árvore.",
    "check_header": "🔍 Comandos registrados na árvore global:",
    "check_empty": "🔍 A árvore global está vazia.",
    "http_error": "⏳ O Discord está limitando as requisições. Aguarde um momento e tente novamente.",
    "internal_error": "💢 Ocorreu um erro interno durante a sincronização.",
    "missing_permissions": "💢 Você não tem permissão de administrador para usar este comando.",
    "missing_argument": "💢 Informe o escopo: `local`, `global`, `clear` ou `check`.",
    "unexpected_error": "❌ Ocorreu um erro inesperado.",
}

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Carrega textos da configuração "sync", mesclando com os padrõe
        config_texts = bot_config.get("sync", {})
        if not isinstance(config_texts, dict):
            config_texts = {}
        self.texts = {**DEFAULT_TEXTS, **config_texts}

    async def _responder(self, ctx: commands.Context, mensagem: str, ephemeral: bool = True):
        """Envia resposta de forma segura, tratando interações e mensagens normais."""
        if len(mensagem) > 2000:
            mensagem = mensagem[:1990] + "..."

        if ctx.interaction:
            if ctx.interaction.response.is_done():
                await ctx.interaction.followup.send(mensagem, ephemeral=ephemeral)
            else:
                await ctx.interaction.response.send_message(mensagem, ephemeral=ephemeral)
        else:
            try:
                await ctx.reply(mensagem)
            except discord.HTTPException as e:
                if e.code == 50035 or "message_reference" in str(e).lower():
                    await ctx.send(mensagem)
                else:
                    raise e

    # ==========================================
    # COMANDO PRINCIPAL
    # ==========================================
    @commands.hybrid_command(name="sync", hidden=True, description="[DEV] Painel de controle da árvore de comandos da Saka.")
    @app_commands.describe(escopo="Escolha o modo de manutenção da árvore de comandos")
    @app_commands.default_permissions(administrator=True)
    @commands.has_permissions(administrator=True)
    async def sync(self, ctx: commands.Context, escopo: Literal["local", "global", "clear", "check"]):
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        executor = ctx.author.name
        logger.info(f"[SYNC] Comando disparado por {executor} com escopo: '{escopo}'")

        try:
            if escopo == "local":
                await self._sync_local(ctx)
            elif escopo == "global":
                await self._sync_global(ctx)
            elif escopo == "clear":
                await self._sync_clear(ctx)
            elif escopo == "check":
                await self._sync_check(ctx)

        except Exception as e:
            await self._handle_sync_error(ctx, e, escopo)

    async def _sync_local(self, ctx: commands.Context):
        guild = ctx.guild
        if not guild:
            return await self._responder(ctx, self.texts["no_guild"])

        logger.info(f"[SYNC LOCAL] Copiando comandos globais temporariamente para a guilda: {guild.name} ({guild.id})")

        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)

        logger.info(f"[SYNC LOCAL SUCESSO] {len(synced)} comandos sincronizados localmente no servidor {guild.id}.")

        msg = self.texts["local_success"].format(count=len(synced))
        await self._responder(ctx, msg)

    async def _sync_global(self, ctx: commands.Context):
        logger.info("[SYNC GLOBAL] Iniciando sincronização na árvore global do Discord.")
        synced = await self.bot.tree.sync()

        logger.info(f"[SYNC GLOBAL SUCESSO] {len(synced)} comandos sincronizados globalmente.")

        msg = self.texts["global_success"].format(count=len(synced)) + "\n" + self.texts["global_note"]
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        guild = ctx.guild
        executor = ctx.author.name
        logger.warning(f"[SYNC CLEAR] Faxina total iniciada por {executor}.")

        if guild:
            self.bot.tree.clear_commands(guild=guild)
            await self.bot.tree.sync(guild=guild)
            logger.info(f"[SYNC CLEAR] Comandos locais da guilda {guild.id} apagados.")

        self.bot.tree.clear_commands(guild=None)
        await self.bot.tree.sync(guild=None)
        logger.info("[SYNC CLEAR] Comandos globais apagados com sucesso da API do Discord.")

        msg = self.texts["clear_success"] + "\n\n" + self.texts["clear_warning"]
        await self._responder(ctx, msg)

    async def _sync_check(self, ctx: commands.Context):
        logger.info("[SYNC CHECK] Verificando comandos globais na API do Discord.")
        tree_commands = await self.bot.tree.fetch_commands(guild=None)
        nomes = [f"`/{cmd.name}`" for cmd in tree_commands]

        if nomes:
            msg = self.texts["check_header"] + " " + ", ".join(nomes)
        else:
            msg = self.texts["check_empty"]

        await self._responder(ctx, msg)

    # --- TRATAMENTO DE ERROS ---
    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        if isinstance(error, discord.HTTPException):
            logger.warning(f"[SYNC HTTP ERROR] O Discord barrou a requisição ({escopo}): {error}")
            await self._responder(ctx, self.texts["http_error"])
        else:
            logger.error(f"[SYNC CRITICAL ERROR] Falha na operação '{escopo}': {error}", exc_info=True)
            await self._responder(ctx, self.texts["internal_error"])

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        executor = ctx.author.name
        if isinstance(error, commands.MissingPermissions):
            logger.warning(f"[SYNC NEGADO] {executor} tentou usar o comando sem permissões de administrador.")
            await self._responder(ctx, self.texts["missing_permissions"])
        elif isinstance(error, commands.MissingRequiredArgument):
            await self._responder(ctx, self.texts["missing_argument"])
        else:
            logger.error(f"[SYNC ERROR HANDLER] Erro não tratado: {error}", exc_info=True)
            await self._responder(ctx, self.texts["unexpected_error"])

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
