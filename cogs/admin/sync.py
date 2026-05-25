import logging
import discord
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # 1. GRUPO PRINCIPAL
    @commands.hybrid_group(name="sync", hidden=True, description="Painel de controle da árvore de comandos da Saka.")
    @commands.has_permissions(administrator=True)
    async def sync(self, ctx: commands.Context):
        """
        Esse bloco só é acionado se o usuário usar o prefixo antigo (!sync) sem passar argumentos.
        No modo Slash (/), o Discord obriga o usuário a escolher um subcomando.
        """
        if ctx.invoked_subcommand is None:
            await ctx.reply("❌ Escopo inválido! Use `/sync local`, `/sync global` ou `/sync limpar`.", ephemeral=True)

    # 2. SUBCOMANDO: LOCAL
    @sync.command(name="local", description="Sincroniza os comandos APENAS neste servidor e limpa os clones globais.")
    async def sync_local(self, ctx: commands.Context):
        await ctx.defer(ephemeral=True)
        guild = ctx.guild
        if not guild:
            return await ctx.reply("❌ B-baka! Eu só posso sincronizar coisas dentro de um servidor!", ephemeral=True)

        try:
            logger.info(f"🔄 Sincronização 'LOCAL' iniciada em: {guild.name} ({guild.id})")
            
            # Injeta no servidor
            self.bot.tree.copy_global_to(guild=guild)
            synced = await self.bot.tree.sync(guild=guild)

            # Varre o global
            self.bot.tree.clear_commands(guild=None)
            await self.bot.tree.sync(guild=None)

            msg = (f"✨ Prontinho! Copiei **{len(synced)}** comandos e forcei eles a existirem apenas neste servidor.\n"
                   f"Também varri o lixo global do Discord. Use logo os seus `/` e não me irrite! 💅")
            await ctx.reply(msg, ephemeral=True)

        except Exception as e:
            await self._handle_sync_error(ctx, e, "local")

    # 3. SUBCOMANDO: GLOBAL
    @sync.command(name="global", description="Sincroniza os comandos para TODOS os servidores (Demora até 1h).")
    async def sync_global(self, ctx: commands.Context):
        await ctx.defer(ephemeral=True)
        
        try:
            logger.info("🔄 Sincronização 'GLOBAL' iniciada.")
            synced = await self.bot.tree.sync()

            msg = (f"🌍 Ugh... Sincronizei **{len(synced)}** comandos **globalmente**.\n"
                   f"Lembre-se: o Discord pode demorar até 1 hora pra atualizar isso para os plebeus em outros servidores! 💅")
            await ctx.reply(msg, ephemeral=True)

        except Exception as e:
            await self._handle_sync_error(ctx, e, "global")

    # 4. LIMPAR
    @sync.command(name="limpar", description="Borracha Absoluta: Apaga todos os comandos do cache do Discord.")
    async def sync_limpar(self, ctx: commands.Context):
        await ctx.defer(ephemeral=True)
        guild = ctx.guild

        try:
            logger.info(f"🔄 Sincronização 'LIMPAR' iniciada em: {guild.name if guild else 'DM'}")
            
            if guild:
                self.bot.tree.clear_commands(guild=guild)
                await self.bot.tree.sync(guild=guild)

            self.bot.tree.clear_commands(guild=None)
            await self.bot.tree.sync(guild=None)

            msg = "🧹 Faxina completa! Apaguei todos os comandos locais e globais do cache do Discord. Estou zerada, chefe!"
            await ctx.reply(msg, ephemeral=True)

        except Exception as e:
            await self._handle_sync_error(ctx, e, "limpar")

    # --- FUNÇÕES DE AJUDA E TRATAMENTO DE ERROS ---

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        """Função utilitária para não repetir código de erro em cada subcomando."""
        if isinstance(error, discord.HTTPException):
            logger.warning(f"Erro HTTP ao sincronizar ({escopo}): {error}")
            await ctx.reply("⏳ O Discord está me limitando! Você tá fazendo isso rápido demais, b-baka!", ephemeral=True)
        else:
            logger.error(f"Erro de sincronização ({escopo}): {error}", exc_info=True)
            await ctx.reply("💢 Ah, ótimo! Deu um erro interno bizarro na hora de sincronizar. Vai olhar o terminal!", ephemeral=True)

    @sync.error
    async def sync_group_error(self, ctx: commands.Context, error: commands.CommandError):
        """Captura erros de permissão para o grupo todo."""
        if isinstance(error, commands.MissingPermissions):
            await ctx.reply("💢 Quem você pensa que é? Só a autoridade máxima do servidor pode me dar esse tipo de ordem! Hmph!!", ephemeral=True)
        else:
            logger.error(f"Erro não tratado no sync: {error}", exc_info=True)
            await ctx.reply("❌ Deu algum problema interno ao tentar executar a manutenção.", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
