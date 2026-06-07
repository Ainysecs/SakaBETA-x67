import logging
from typing import Literal
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_msg(self, path: str, default: str) -> str:
        caminho_completo = f"locales.pt_br.admin.sync.{path}"
        return str(self.bot.config.get(caminho_completo, default))

    async def _responder(self, ctx: commands.Context, mensagem: str):
        if len(mensagem) > 2000:
            mensagem = mensagem[:1990] + "..."

        if ctx.interaction:
            if ctx.interaction.response.is_done():
                await ctx.interaction.followup.send(mensagem, ephemeral=True)
            else:
                await ctx.interaction.response.send_message(mensagem, ephemeral=True)
        else:
            try:
                await ctx.reply(mensagem)
            except discord.HTTPException as e:
                if e.code == 50035 or "message_reference" in str(e).lower():
                    await ctx.send(mensagem)
                else:
                    raise e

    # ==========================================
    #              COMANDO PRINCIPAL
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
            msg = self._get_msg("errors.not_in_guild", "❌ Erro: Comando restrito a servidores.")
            return await self._responder(ctx, msg)

        logger.info(f"[SYNC LOCAL] Copiando comandos globais temporariamente para a guilda: {guild.name} ({guild.id})")

        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)

        logger.info(f"[SYNC LOCAL SUCESSO] {len(synced)} comandos sincronizados localmente no servidor {guild.id}.")

        msg = self._get_msg("responses.local_success", "✅ **{count}** comandos sincronizados localmente.").format(count=len(synced))
        await self._responder(ctx, msg)

    async def _sync_global(self, ctx: commands.Context):
        logger.info("[SYNC GLOBAL] Iniciando sincronização na árvore global do Discord.")
        synced = await self.bot.tree.sync()

        logger.info(f"[SYNC GLOBAL SUCESSO] {len(synced)} comandos sincronizados globalmente.")

        msg = self._get_msg("responses.global_success", "✅ **{count}** comandos sincronizados globalmente.").format(count=len(synced))
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        guild = ctx.guild
        executor = ctx.author.name
        logger.warning(f"[SYNC CLEAR] Faxina total iniciada por {executor} (Mantendo RAM intacta).")

        if guild:
            await self.bot.http.bulk_upsert_guild_commands(self.bot.user.id, guild.id, [])
            logger.info(f"[SYNC CLEAR] Comandos locais da guilda {guild.id} apagados no Discord.")

        await self.bot.http.bulk_upsert_global_commands(self.bot.user.id, [])
        logger.info("[SYNC CLEAR] Comandos globais apagados com sucesso da API do Discord.")

        msg = self._get_msg("responses.clear_success", "🧹 Faxina completa na API do Discord (Memória local preservada).")
        await self._responder(ctx, msg)

    async def _sync_check(self, ctx: commands.Context):
        logger.info("[SYNC CHECK] Verificando comandos globais na API do Discord.")
        tree_commands = await self.bot.tree.fetch_commands(guild=None)
        nomes = [f"`/{cmd.name}`" for cmd in tree_commands]

        if nomes:
            lista = ", ".join(nomes)
            msg = self._get_msg("responses.check_populated", "🔍 Comandos ativos:\n{lista}").format(lista=lista)
        else:
            msg = self._get_msg("responses.check_empty", "🔍 A árvore global está limpa.")

        await self._responder(ctx, msg)

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        if isinstance(error, discord.HTTPException):
            logger.warning(f"[SYNC HTTP ERROR] O Discord barrou a requisição ({escopo}): {error}")
            msg = self._get_msg("errors.rate_limit", "⏳ Rate limit atingido.")
        else:
            logger.error(f"[SYNC CRITICAL ERROR] Falha na operação '{escopo}': {error}", exc_info=True)
            msg = self._get_msg("errors.internal_error", "💢 Erro interno.")
        
        await self._responder(ctx, msg)

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        executor = ctx.author.name
        
        if isinstance(error, commands.MissingPermissions):
            logger.warning(f"[SYNC NEGADO] {executor} tentou usar o comando sem permissões.")
            msg = self._get_msg("errors.missing_permissions", "💢 Permissão negada.")
        elif isinstance(error, commands.MissingRequiredArgument):
            msg = self._get_msg("errors.missing_argument", "💢 Argumento faltando.")
        else:
            logger.error(f"[SYNC ERROR HANDLER] Erro não tratado: {error}", exc_info=True)
            msg = self._get_msg("errors.generic", "❌ Ocorreu um erro.")

        await self._responder(ctx, msg)

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
