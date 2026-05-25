import logging
from typing import Literal
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # 1. COMANDO PRINCIPAL ÚNICO
    @commands.hybrid_command(name="sync", hidden=True, description="Painel de controle da árvore de comandos da Saka.")
    @app_commands.describe(escopo="Escolha o modo de manutenção da árvore de comandos")
    @commands.has_permissions(administrator=True) 
    async def sync(self, ctx: commands.Context, escopo: Literal["local", "global", "limpar"]):
        """
        O uso do Literal obriga o Discord a criar um menu dropdown (gaveta)
        dentro do comando /sync, mantendo o menu geral limpo.
        """
        await ctx.defer(ephemeral=True)

        try:
            # Chama a função correspondente ao escopo escolhido
            if escopo == "local":
                await self._sync_local(ctx)
            elif escopo == "global":
                await self._sync_global(ctx)
            elif escopo == "limpar":
                await self._sync_limpar(ctx)
                
        except Exception as e:
            await self._handle_sync_error(ctx, e, escopo)

    # --- FUNÇÕES INTERNAS ---
    # Separa a lógica

    async def _sync_local(self, ctx: commands.Context):
        guild = ctx.guild
        if not guild:
            return await ctx.followup.send("❌ B-baka! Eu só posso sincronizar coisas dentro de um servidor!", ephemeral=True)

        logger.info(f"🔄 Sincronização 'LOCAL' iniciada em: {guild.name} ({guild.id})")
        
        # 1. Injeta os comandos atuais no servidor
        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)

        # 2. Limpa a árvore global para evitar duplicatas (fantasmas)
        self.bot.tree.clear_commands(guild=None)
        await self.bot.tree.sync(guild=None)

        msg = (f"✨ Prontinho! Copiei **{len(synced)}** comandos e forcei eles a existirem apenas neste servidor.\n"
               f"Também varri o lixo global do Discord. Use logo os seus `/` e não me irrite! 💅")
        await ctx.followup.send(msg, ephemeral=True)

    async def _sync_global(self, ctx: commands.Context):
        logger.info("🔄 Sincronização 'GLOBAL' iniciada.")
        synced = await self.bot.tree.sync()

        msg = (f"🌍 Ugh... Sincronizei **{len(synced)}** comandos **globalmente**.\n"
               f"Lembre-se: o Discord pode demorar até 1 hora pra atualizar isso para os plebeus em outros servidores! 💅")
        await ctx.followup.send(msg, ephemeral=True)

    async def _sync_limpar(self, ctx: commands.Context):
        guild = ctx.guild
        logger.info(f"🔄 Sincronização 'LIMPAR' iniciada em: {guild.name if guild else 'DM'}")
        
        # Zera tudo
        if guild:
            self.bot.tree.clear_commands(guild=guild)
            await self.bot.tree.sync(guild=guild)

        self.bot.tree.clear_commands(guild=None)
        await self.bot.tree.sync(guild=None)

        msg = "🧹 Faxina completa! Apaguei todos os comandos locais e globais do cache do Discord. Estou zerada, chefe!"
        await ctx.followup.send(msg, ephemeral=True)


    # --- TRATAMENTO DE ERROS ---

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        if isinstance(error, discord.HTTPException):
            logger.warning(f"Erro HTTP ao sincronizar ({escopo}): {error}")
            await ctx.followup.send("⏳ O Discord está me limitando! Você tá fazendo isso rápido demais, b-baka!", ephemeral=True)
        else:
            logger.error(f"Erro de sincronização ({escopo}): {error}", exc_info=True)
            await ctx.followup.send("💢 Ah, ótimo! Deu um erro interno bizarro na hora de sincronizar. Vai olhar o terminal!", ephemeral=True)

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        # Como o erro de permissão ocorre antes do comando rodar, não há defer() ainda.
        if isinstance(error, commands.MissingPermissions):
            await ctx.reply("💢 Quem você pensa que é? Só a autoridade máxima do servidor pode me dar esse tipo de ordem! Hmph!!", ephemeral=True)
        else:
            logger.error(f"Erro não tratado no sync: {error}", exc_info=True)
            # Usa getattr para checar se a resposta já foi iniciada pelo defer
            if getattr(ctx.interaction.response, 'is_done', lambda: False)():
                await ctx.followup.send("❌ Deu algum problema interno.", ephemeral=True)
            else:
                await ctx.reply("❌ Deu algum problema interno.", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))