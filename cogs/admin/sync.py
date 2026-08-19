import asyncio
import logging
from typing import Literal, Optional

import discord
from discord import app_commands
from discord.ext import commands
from discord.http import Route

logger = logging.getLogger('saka.cogs.admin')


class SakaCoreAdmin(commands.Cog):
    """Comando administrativo para gerenciar a árvore de comandos slash da Saka."""

    REQUIRED_KEYS = [
        "no_guild", "local_success", "global_success", "global_note",
        "clear_success", "clear_warning", "check_header", "check_empty",
        "http_error", "internal_error", "missing_permissions",
        "missing_argument", "unexpected_error", "clear_confirmation_required",
        "cooldown_message"
    ]

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Carrega as mensagens do locale ativo (ex: locales/pt_br/sync.json)
        self.messages = self.bot.config.get_locale("sync")

        # Valida chaves obrigatórias e preenche com placeholder se faltar
        missing = [key for key in self.REQUIRED_KEYS if key not in self.messages]
        if missing:
            logger.error(
                "Chaves de locale ausentes para o cog 'sync': %s",
                ", ".join(missing)
            )
            for key in missing:
                self.messages[key] = f"<{key}>"

    async def _responder(self, ctx: commands.Context, mensagem: str, ephemeral: bool = True):
        """Envia resposta híbrida com tratamento de interações e prefixo."""
        if len(mensagem) > 2000:
            mensagem = mensagem[:1990] + "..."

        if ctx.interaction:
            if ctx.interaction.response.is_done():
                await ctx.interaction.followup.send(mensagem, ephemeral=ephemeral)
            else:
                await ctx.interaction.response.defer(ephemeral=ephemeral)
                await ctx.interaction.followup.send(mensagem, ephemeral=ephemeral)
        else:
            try:
                await ctx.reply(mensagem)
            except discord.HTTPException as e:
                if e.code == 50035 or "message_reference" in str(e).lower():
                    await ctx.send(mensagem)
                else:
                    raise

# -----
@commands.hybrid_command(
    name="sync",
    hidden=True,
    description="[DEV] Painel de controle da árvore de comandos da Saka."
)
@app_commands.describe(
    escopo="Escolha o modo de manutenção da árvore de comandos",
    confirmacao="Digite -y para confirmar a faxina total (apenas para escopo='clear')"
)
@app_commands.default_permissions(administrator=True)
@app_commands.checks.has_permissions(administrator=True)
@commands.has_permissions(administrator=True)
@commands.cooldown(1, 30, commands.BucketType.guild)
async def sync(
    self,
    ctx: commands.Context,
    escopo: Literal["local", "global", "clear", "check"],
    confirmacao: Optional[str] = None
):
    """Gerencia a árvore de comandos do bot."""
    if ctx.interaction:
        # Para slash commands, fazemos defer para evitar timeout
        await ctx.interaction.response.defer(ephemeral=True)
        await self._execute_sync(ctx, escopo, confirmacao)
    else:
        # Para comandos de prefixo, mantemos o typing indicator ativo
        async with ctx.typing():
            await self._execute_sync(ctx, escopo, confirmacao)

async def _execute_sync(
    self,
    ctx: commands.Context,
    escopo: str,
    confirmacao: Optional[str]
):
    """Lógica central do comando sync, separada para reuso."""
    logger.info(f"[SYNC] Comando disparado por {ctx.author.name} com escopo: '{escopo}'")

    if escopo == "clear" and confirmacao != "-y":
        return await self._responder(ctx, self.messages["clear_confirmation_required"])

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

# -----

    async def _sync_local(self, ctx: commands.Context):
        guild = ctx.guild
        if not guild:
            return await self._responder(ctx, self.messages["no_guild"])

        logger.info(f"[SYNC LOCAL] Copiando comandos globais para a guilda: {guild.name} ({guild.id})")
        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)
        logger.info(f"[SYNC LOCAL SUCESSO] {len(synced)} comandos sincronizados localmente no servidor {guild.id}.")
        await self._responder(ctx, self.messages["local_success"].format(count=len(synced)))

    async def _sync_global(self, ctx: commands.Context):
        logger.info("[SYNC GLOBAL] Iniciando sincronização na árvore global do Discord.")
        synced = await self.bot.tree.sync()
        logger.info(f"[SYNC GLOBAL SUCESSO] {len(synced)} comandos sincronizados globalmente.")
        msg = self.messages["global_success"].format(count=len(synced)) + "\n" + self.messages["global_note"]
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        guild = ctx.guild
        executor = ctx.author.name
        logger.warning(f"[SYNC CLEAR] Faxina total iniciada por {executor}.")

        app_id = self.bot.application_id or (await self.bot.application_info()).id
        deleted_global = 0
        deleted_guild = 0

        if guild:
            guild_commands = await self.bot.tree.fetch_commands(guild=guild)
            routes = [
                Route(
                    'DELETE',
                    '/applications/{app_id}/guilds/{guild_id}/commands/{cmd_id}',
                    app_id=app_id,
                    guild_id=guild.id,
                    cmd_id=cmd.id
                )
                for cmd in guild_commands
            ]
            results = await asyncio.gather(
                *[self._delete_command(route) for route in routes],
                return_exceptions=True
            )
            deleted_guild = sum(1 for r in results if r is True)
            logger.info(f"[SYNC CLEAR] {deleted_guild} comandos locais da guilda {guild.id} apagados.")

        global_commands = await self.bot.tree.fetch_commands(guild=None)
        routes = [
            Route(
                'DELETE',
                '/applications/{app_id}/commands/{cmd_id}',
                app_id=app_id,
                cmd_id=cmd.id
            )
            for cmd in global_commands
        ]
        results = await asyncio.gather(
            *[self._delete_command(route) for route in routes],
            return_exceptions=True
        )
        deleted_global = sum(1 for r in results if r is True)
        logger.info(f"[SYNC CLEAR] {deleted_global} comandos globais apagados com sucesso da API do Discord.")

        msg = self.messages["clear_success"].format(
            global_count=deleted_global,
            guild_count=deleted_guild
        ) + "\n\n" + self.messages["clear_warning"]
        await self._responder(ctx, msg)

    async def _delete_command(self, route: Route) -> bool:
        try:
            await self.bot.http.request(route)
            return True
        except discord.HTTPException as e:
            logger.warning(f"[SYNC CLEAR] Falha ao deletar comando via {route.method} {route.path}: {e}")
            return False

    async def _sync_check(self, ctx: commands.Context):
        logger.info("[SYNC CHECK] Verificando comandos globais na API do Discord.")
        tree_commands = await self.bot.tree.fetch_commands(guild=None)
        nomes = [f"`/{cmd.name}`" for cmd in tree_commands]

        if nomes:
            msg = self.messages["check_header"] + " " + ", ".join(nomes)
        else:
            msg = self.messages["check_empty"]

        await self._responder(ctx, msg)

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        if isinstance(error, discord.Forbidden):
            logger.warning(f"[SYNC FORBIDDEN] Permissões insuficientes para '{escopo}': {error}")
            await self._responder(ctx, self.messages["http_error"])
        elif isinstance(error, discord.NotFound):
            logger.warning(f"[SYNC NOT FOUND] Recurso não encontrado para '{escopo}': {error}")
            await self._responder(ctx, self.messages["http_error"])
        elif isinstance(error, discord.HTTPException):
            logger.warning(f"[SYNC HTTP ERROR] O Discord barrou a requisição ({escopo}): {error}")
            await self._responder(ctx, self.messages["http_error"])
        else:
            logger.error(f"[SYNC CRITICAL ERROR] Falha na operação '{escopo}': {error}", exc_info=True)
            await self._responder(ctx, self.messages["internal_error"])

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            logger.warning(f"[SYNC NEGADO] {ctx.author.name} tentou usar o comando sem permissões de administrador.")
            await self._responder(ctx, self.messages["missing_permissions"])
        elif isinstance(error, commands.MissingRequiredArgument):
            await self._responder(ctx, self.messages["missing_argument"])
        elif isinstance(error, commands.CommandOnCooldown):
            retry_after = getattr(error, "retry_after", 0)
            await self._responder(ctx, self.messages["cooldown_message"].format(seconds=int(retry_after)))
        else:
            logger.error(f"[SYNC ERROR HANDLER] Erro não tratado: {error}", exc_info=True)
            await self._responder(ctx, self.messages["unexpected_error"])

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))