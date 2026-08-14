import asyncio
import logging
from typing import Literal
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

DEFAULT_MSGS = {
    "not_in_guild": "Este comando só pode ser usado em servidores.",
    "local_success": "{count} comandos sincronizados localmente.",
    "global_success": "{count} comandos sincronizados globalmente.",
    "clear_success": "Faxina completa. {count} comandos removidos da API.",
    "drain_success": "Drenagem completa. Nenhum comando restante na API.",
    "drain_partial": "Drenagem parcial. {count} comandos ainda persistem.",
    "drain_unknown": "Não foi possível verificar o status da drenagem.",
    "drain_start": "Drenagem em andamento... Isso pode levar alguns segundos.",
    "check_no_ai": "Nenhum comando /ai encontrado na API.",
    "check_ai_found": "Comando /ai encontrado na API.",
    "check_title": "Diagnóstico de comandos",
    "check_stats": "Estatísticas",
    "check_global_count": "Globais: {count}",
    "check_guild_count": "Da guild: {count}",
    "check_global_commands": "Comandos globais",
    "check_guild_commands": "Comandos da guild",
    "check_none": "(nenhum)",
    "check_more": "... e mais {count} comandos",
    "error_rate_limit": "Rate limit atingido. Aguarde alguns minutos.",
    "error_http": "Falha na requisição ao Discord.",
    "error_internal": "Erro interno.",
    "error_missing_permissions": "Permissão negada.",
    "error_missing_argument": "Argumento faltando.",
    "error_generic": "Ocorreu um erro.",
}

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_msgs(self) -> dict:
        """
        Retorna as mensagens localizadas para o módulo de administração/sync.
        """
        return self.bot.config.get_locale("admin.sync", DEFAULT_MSGS)

    async def _responder(self, ctx: commands.Context, mensagem: str):
        if len(mensagem) > 2000:
            chunks = [mensagem[i:i+1900] for i in range(0, len(mensagem), 1900)]
            for chunk in chunks:
                await self._send_single_response(ctx, chunk)
        else:
            await self._send_single_response(ctx, mensagem)

    async def _send_single_response(self, ctx: commands.Context, mensagem: str):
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
    @app_commands.checks.has_permissions(administrator=True)
    @commands.has_permissions(administrator=True) 
    async def sync(self, ctx: commands.Context, escopo: Literal["local", "global", "clear", "drain", "check"]):
        await ctx.defer(ephemeral=True)

        executor = ctx.author.name
        logger.info(f"[SYNC] Comando disparado por {executor} com escopo: '{escopo}'")

        try:
            if escopo == "local":
                await self._sync_local(ctx)
            elif escopo == "global":
                await self._sync_global(ctx)
            elif escopo == "clear":
                await self._sync_clear(ctx)
            elif escopo == "drain":
                await self._sync_drain(ctx)
            elif escopo == "check":
                await self._sync_check(ctx)

        except Exception as e:
            await self._handle_sync_error(ctx, e, escopo)

    async def _sync_local(self, ctx: commands.Context):
        msgs = self._get_msgs()
        guild = ctx.guild
        
        if not guild:
            return await self._responder(ctx, msgs["not_in_guild"])

        logger.info(f"[SYNC LOCAL] Copiando comandos globais temporariamente para a guilda: {guild.name} ({guild.id})")

        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)

        logger.info(f"[SYNC LOCAL SUCESSO] {len(synced)} comandos sincronizados localmente no servidor {guild.id}.")

        msg = msgs["local_success"].replace("{count}", str(len(synced)))
        await self._responder(ctx, msg)

    async def _sync_global(self, ctx: commands.Context):
        msgs = self._get_msgs()
        
        logger.info("[SYNC GLOBAL] Iniciando sincronização na árvore global do Discord.")
        synced = await self.bot.tree.sync()

        logger.info(f"[SYNC GLOBAL SUCESSO] {len(synced)} comandos sincronizados globalmente.")

        msg = msgs["global_success"].replace("{count}", str(len(synced)))
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        msgs = self._get_msgs()
        guild = ctx.guild
        executor = ctx.author.name
        app_id = self.bot.application_id or self.bot.user.id
        
        logger.warning(f"[SYNC CLEAR] Faxina total iniciada por {executor} (Limpando API + local)")

        deleted_count = 0
        
        # 1. Buscar e deletar comandos globais individualmente
        try:
            global_commands = await self.bot.http.get_global_commands(app_id)
            logger.info(f"[SYNC CLEAR] {len(global_commands)} comandos globais encontrados na API")
            
            for cmd in global_commands:
                try:
                    await self.bot.http.delete_global_command(app_id, cmd['id'])
                    deleted_count += 1
                    logger.info(f"[SYNC CLEAR] Deletado comando global: /{cmd['name']} (ID: {cmd['id']})")
                except Exception as e:
                    logger.error(f"[SYNC CLEAR] Erro ao deletar comando global /{cmd['name']}: {e}")
        except Exception as e:
            logger.error(f"[SYNC CLEAR] Erro ao buscar comandos globais: {e}")

        # 2. Buscar e deletar comandos da guild individualmente
        if guild:
            try:
                guild_commands = await self.bot.http.get_guild_commands(app_id, guild.id)
                logger.info(f"[SYNC CLEAR] {len(guild_commands)} comandos da guild encontrados na API")
                
                for cmd in guild_commands:
                    try:
                        await self.bot.http.delete_guild_command(app_id, guild.id, cmd['id'])
                        deleted_count += 1
                        logger.info(f"[SYNC CLEAR] Deletado comando da guild: /{cmd['name']} (ID: {cmd['id']})")
                    except Exception as e:
                        logger.error(f"[SYNC CLEAR] Erro ao deletar comando da guild /{cmd['name']}: {e}")
            except Exception as e:
                logger.error(f"[SYNC CLEAR] Erro ao buscar comandos da guild: {e}")

        # 3. Bulk delete como garantia extra
        try:
            await self.bot.http.bulk_upsert_global_commands(app_id, [])
            if guild:
                await self.bot.http.bulk_upsert_guild_commands(app_id, guild.id, [])
            logger.info("[SYNC CLEAR] Bulk delete executado como garantia")
        except Exception as e:
            logger.error(f"[SYNC CLEAR] Erro no bulk delete: {e}")

        # 4. Limpar árvore local
        self.bot.tree.clear_commands(guild=None)
        if guild:
            self.bot.tree.clear_commands(guild=guild)

        # 5. Aguardar propagação
        await asyncio.sleep(2)

        logger.info(f"[SYNC CLEAR] Faxina completa: {deleted_count} comandos deletados individualmente")

        msg = msgs["clear_success"].replace("{count}", str(deleted_count))
        await self._responder(ctx, msg)

    async def _sync_drain(self, ctx: commands.Context):
        """Drenagem forçada para casos extremos de comandos fantasmas"""
        msgs = self._get_msgs()
        guild = ctx.guild
        executor = ctx.author.name
        app_id = self.bot.application_id or self.bot.user.id
        
        logger.warning(f"[SYNC DRAIN] Drenagem forçada iniciada por {executor}")
        
        # Avisar sobre o tempo de espera
        await self._responder(ctx, msgs["drain_start"])
        
        # Método 1: Deletar todos individualmente (mais confiável)
        try:
            global_commands = await self.bot.http.get_global_commands(app_id)
            for cmd in global_commands:
                try:
                    await self.bot.http.delete_global_command(app_id, cmd['id'])
                    logger.info(f"[SYNC DRAIN] Deletado: /{cmd['name']}")
                    await asyncio.sleep(0.5)  # Evitar rate limit
                except Exception as e:
                    logger.error(f"[SYNC DRAIN] Falha ao deletar /{cmd['name']}: {e}")
        except Exception as e:
            logger.error(f"[SYNC DRAIN] Erro ao buscar globais: {e}")
        
        # Método 2: Deletar da guild
        if guild:
            try:
                guild_commands = await self.bot.http.get_guild_commands(app_id, guild.id)
                for cmd in guild_commands:
                    try:
                        await self.bot.http.delete_guild_command(app_id, guild.id, cmd['id'])
                        logger.info(f"[SYNC DRAIN] Deletado da guild: /{cmd['name']}")
                        await asyncio.sleep(0.5)
                    except Exception as e:
                        logger.error(f"[SYNC DRAIN] Falha ao deletar /{cmd['name']} da guild: {e}")
            except Exception as e:
                logger.error(f"[SYNC DRAIN] Erro ao buscar da guild: {e}")
        
        # Método 3: Bulk upsert vazio
        try:
            await self.bot.http.bulk_upsert_global_commands(app_id, [])
            if guild:
                await self.bot.http.bulk_upsert_guild_commands(app_id, guild.id, [])
        except Exception as e:
            logger.error(f"[SYNC DRAIN] Erro no bulk: {e}")
        
        # Método 4: Limpar cache local agressivamente
        self.bot.tree.clear_commands(guild=None)
        if guild:
            self.bot.tree.clear_commands(guild=guild)
        
        # Resetar caches internos
        if hasattr(self.bot.tree, '_global_commands'):
            self.bot.tree._global_commands.clear()
        if guild and hasattr(self.bot.tree, '_guild_commands'):
            self.bot.tree._guild_commands.pop(guild.id, None)
        
        # Aguardar propagação
        await asyncio.sleep(5)
        
        # Verificar se realmente limpou
        try:
            remaining_global = await self.bot.http.get_global_commands(app_id)
            remaining_count = len(remaining_global)
            
            if guild:
                remaining_guild = await self.bot.http.get_guild_commands(app_id, guild.id)
                remaining_count += len(remaining_guild)
        except:
            remaining_count = -1
        
        if remaining_count == 0:
            msg = msgs["drain_success"]
        elif remaining_count > 0:
            msg = msgs["drain_partial"].replace("{count}", str(remaining_count))
        else:
            msg = msgs["drain_unknown"]
        
        logger.info(f"[SYNC DRAIN] Resultado: {msg}")
        await self._responder(ctx, msg)

    async def _sync_check(self, ctx: commands.Context):
        """Verificação detalhada de comandos na API"""
        msgs = self._get_msgs()
        app_id = self.bot.application_id or self.bot.user.id
        guild = ctx.guild
        
        logger.info("[SYNC CHECK] Verificando comandos na API do Discord")
        
        # Buscar comandos globais
        try:
            global_commands = await self.bot.http.get_global_commands(app_id)
        except Exception as e:
            logger.error(f"[SYNC CHECK] Erro ao buscar globais: {e}")
            global_commands = []
        
        # Buscar comandos da guild
        guild_commands = []
        if guild:
            try:
                guild_commands = await self.bot.http.get_guild_commands(app_id, guild.id)
            except Exception as e:
                logger.error(f"[SYNC CHECK] Erro ao buscar da guild: {e}")
        
        # Procurar especificamente o /ai
        ai_global = [cmd for cmd in global_commands if cmd['name'] == 'ai']
        ai_guild = [cmd for cmd in guild_commands if cmd['name'] == 'ai']
        
        msg_parts = []
        msg_parts.append(f"**{msgs['check_title']}**")
        msg_parts.append("")
        msg_parts.append(f"**{msgs['check_stats']}:**")
        msg_parts.append(f"• {msgs['check_global_count'].replace('{count}', str(len(global_commands)))}")
        if guild:
            msg_parts.append(f"• {msgs['check_guild_count'].replace('{count}', str(len(guild_commands)))}")
        
        # Verificar /ai especificamente
        if ai_global or ai_guild:
            msg_parts.append("")
            msg_parts.append(f"⚠️ {msgs['check_ai_found']}")
            
            for cmd in ai_global:
                msg_parts.append(f"• Global: ID `{cmd['id']}`")
                msg_parts.append(f"  - App ID: `{cmd.get('application_id', 'N/A')}`")
                msg_parts.append(f"  - Version: `{cmd.get('version', 'N/A')}`")
            
            for cmd in ai_guild:
                msg_parts.append(f"• Guild: ID `{cmd['id']}`")
                msg_parts.append(f"  - Guild ID: `{cmd.get('guild_id', 'N/A')}`")
        else:
            msg_parts.append("")
            msg_parts.append(f"✅ {msgs['check_no_ai']}")
        
        # Listar todos os comandos
        msg_parts.append("")
        msg_parts.append(f"**{msgs['check_global_commands']}:**")
        if global_commands:
            for cmd in global_commands[:20]:  # Limitar a 20 para não estourar
                msg_parts.append(f"• `/{cmd['name']}` (ID: `{cmd['id']}`)")
            if len(global_commands) > 20:
                msg_parts.append(msgs['check_more'].replace("{count}", str(len(global_commands) - 20)))
        else:
            msg_parts.append(msgs['check_none'])
        
        if guild:
            msg_parts.append("")
            msg_parts.append(f"**{msgs['check_guild_commands']}:**")
            if guild_commands:
                for cmd in guild_commands[:20]:
                    msg_parts.append(f"• `/{cmd['name']}` (ID: `{cmd['id']}`)")
                if len(guild_commands) > 20:
                    msg_parts.append(msgs['check_more'].replace("{count}", str(len(guild_commands) - 20)))
            else:
                msg_parts.append(msgs['check_none'])
        
        msg = "\n".join(msg_parts)
        await self._responder(ctx, msg)

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        msgs = self._get_msgs()
        
        if isinstance(error, discord.HTTPException):
            if error.code == 429:
                logger.warning(f"[SYNC HTTP ERROR] Rate limit em '{escopo}': {error}")
                msg = msgs["error_rate_limit"]
            else:
                logger.warning(f"[SYNC HTTP ERROR] O Discord barrou a requisição ({escopo}): {error}")
                msg = msgs["error_http"]
        else:
            logger.error(f"[SYNC CRITICAL ERROR] Falha na operação '{escopo}': {error}", exc_info=True)
            msg = msgs["error_internal"]
        
        await self._responder(ctx, msg)

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        msgs = self._get_msgs()
        executor = ctx.author.name
        
        if isinstance(error, (commands.MissingPermissions, app_commands.errors.MissingPermissions)):
            logger.warning(f"[SYNC NEGADO] {executor} tentou usar o comando sem permissões.")
            msg = msgs["error_missing_permissions"]
        elif isinstance(error, commands.MissingRequiredArgument):
            msg = msgs["error_missing_argument"]
        else:
            logger.error(f"[SYNC ERROR HANDLER] Erro não tratado: {error}", exc_info=True)
            msg = msgs["error_generic"]
        
        await self._responder(ctx, msg)

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
