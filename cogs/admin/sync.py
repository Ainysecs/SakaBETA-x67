import asyncio
import logging
from typing import Literal, Optional
import discord
from discord import app_commands
from discord.ext import commands
from discord.http import Route

from config.config import bot_config
logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    """Comando administrativo para gerenciar a árvore de comandos slash da Saka."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.texts = bot_config.get_locale("sync", default={})

        required_keys = [
            "no_guild", "local_success", "global_success", "global_note",
            "clear_success", "clear_warning", "check_header", "check_empty",
            "http_error", "internal_error", "missing_permissions",
            "missing_argument", "unexpected_error", "clear_confirmation_required"
        ]

        missing = [k for k in required_keys if k not in self.texts]
        if missing:
            raise RuntimeError(
                f"❌ Arquivo de localização 'sync' está incompleto. "
                f"Chaves faltando: {', '.join(missing)}"
            )

        logger.info("✅ Textos do módulo 'sync' carregados com sucesso.")

    def _text(self, key: str, **kwargs) -> str:
        """Busca uma mensagem no dicionário carregado."""
        msg = self.texts.get(key)
        if msg is None:
            logger.error(f"⚠️ Chave de texto '{key}' não encontrada no locale 'sync'.")
            return f"⚠️ [FALTA TEXTO: {key}]"

        try:
            return msg.format(**kwargs)
        except KeyError as e:
            logger.error(
                f"⚠️ Placeholder '{{{e}}}' faltando no texto '{key}'. "
                f"Texto original: {msg}"
            )
            return f"⚠️ [Erro interno de formatação: {key}]"

    async def _responder(self, ctx: commands.Context, mensagem: str, ephemeral: bool = True):
        """Envia resposta de forma híbrida, com tratamento de interações e prefixo."""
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
                    raise

    @commands.hybrid_command(name="sync",hidden=True,description="[DEV] Painel de controle da árvore de comandos da Saka.")
    @app_commands.describe(escopo="Escolha o modo de manutenção da árvore de comandos",confirmacao="Digite -y para confirmar a faxina total (apenas para escopo='clear')")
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
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        executor = ctx.author.name
        logger.info(f"[SYNC] Comando disparado por {executor} com escopo: '{escopo}'")

        if escopo == "clear" and confirmacao != "-y":
            return await self._responder(ctx, self._text("clear_confirmation_required"))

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
        """Copia comandos globais para a guilda atual e sincroniza localmente."""
        guild = ctx.guild
        if not guild:
            return await self._responder(ctx, self._text("no_guild"))

        logger.info(f"[SYNC LOCAL] Copiando comandos globais temporariamente para a guilda: {guild.name} ({guild.id})")
        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)
        logger.info(f"[SYNC LOCAL SUCESSO] {len(synced)} comandos sincronizados localmente no servidor {guild.id}.")
        await self._responder(ctx, self._text("local_success", count=len(synced)))

    async def _sync_global(self, ctx: commands.Context):
        """Sincroniza todos os comandos globais na API do Discord."""
        logger.info("[SYNC GLOBAL] Iniciando sincronização na árvore global do Discord.")
        synced = await self.bot.tree.sync()
        logger.info(f"[SYNC GLOBAL SUCESSO] {len(synced)} comandos sincronizados globalmente.")
        msg = self._text("global_success", count=len(synced)) + "\n" + self._text("global_note")
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        """Remove todos os comandos da API do Discord sem afetar a árvore interna.

        Dessa forma, os comandos podem ser restaurados com um simples `sync local`
        ou `sync global`, sem necessidade de reiniciar o bot.
        """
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

        msg = self._text(
            "clear_success",
            global_count=deleted_global,
            guild_count=deleted_guild
        ) + "\n\n" + self._text("clear_warning")
        await self._responder(ctx, msg)

    async def _delete_command(self, route: Route) -> bool:
        """Deleta um comando via requisição HTTP direta. Retorna True se sucesso."""
        try:
            await self.bot.http.request(route)
            return True
        except discord.HTTPException as e:
            logger.warning(f"[SYNC CLEAR] Falha ao deletar comando via {route.method} {route.path}: {e}")
            return False

    async def _sync_check(self, ctx: commands.Context):
        """Lista os comandos globais registrados na API do Discord."""
        logger.info("[SYNC CHECK] Verificando comandos globais na API do Discord.")
        tree_commands = await self.bot.tree.fetch_commands(guild=None)
        nomes = [f"`/{cmd.name}`" for cmd in tree_commands]

        if nomes:
            msg = self._text("check_header") + " " + ", ".join(nomes)
        else:
            msg = self._text("check_empty")

        await self._responder(ctx, msg)

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        """Trata erros durante as operações de sincronização."""
        if isinstance(error, discord.HTTPException):
            logger.warning(f"[SYNC HTTP ERROR] O Discord barrou a requisição ({escopo}): {error}")
            await self._responder(ctx, self._text("http_error"))
        else:
            logger.error(f"[SYNC CRITICAL ERROR] Falha na operação '{escopo}': {error}", exc_info=True)
            await self._responder(ctx, self._text("internal_error"))

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        """Handler de erros do comando sync."""
        executor = ctx.author.name
        if isinstance(error, commands.MissingPermissions):
            logger.warning(f"[SYNC NEGADO] {executor} tentou usar o comando sem permissões de administrador.")
            await self._responder(ctx, self._text("missing_permissions"))
        elif isinstance(error, commands.MissingRequiredArgument):
            await self._responder(ctx, self._text("missing_argument"))
        elif isinstance(error, commands.CommandOnCooldown):
            await self._responder(ctx, f"⏳ Aguarde {error.retry_after:.0f} segundos antes de usar novamente.")
        else:
            logger.error(f"[SYNC ERROR HANDLER] Erro não tratado: {error}", exc_info=True)
            await self._responder(ctx, self._text("unexpected_error"))

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
