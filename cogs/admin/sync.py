import logging
from typing import Literal
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # funciona tanto com !sync quanto /sync
    @commands.hybrid_command(name="sync", hidden=True, description="Sincroniza a árvore de comandos da Saka.")
    @app_commands.describe(escopo="O que você deseja fazer com os comandos do Discord?")
    @commands.has_permissions(administrator=True) 
    async def sync(self, ctx: commands.Context, escopo: Literal["local", "global", "limpar"] = "local"):

        # mensagens técnicas de sync são efêmeras
        await ctx.defer(ephemeral=True)

        guild = ctx.guild
        if not guild:
            await ctx.reply("❌ B-baka! Eu só posso sincronizar coisas dentro de um servidor!", ephemeral=True)
            return

        try:
            logger.info(f"🔄 Sincronização '{escopo.upper()}' iniciada em: {guild.name} ({guild.id})")

            if escopo == "local":
                # 1. Injeta os comandos atuais na árvore do servidor
                self.bot.tree.copy_global_to(guild=guild)
                synced = await self.bot.tree.sync(guild=guild)

                # 2. Limpa a árvore global do Discord.
                # Isso mata os fantasmas e garante que o Discord não mostre comandos duplicados.
                self.bot.tree.clear_commands(guild=None)
                await self.bot.tree.sync(guild=None)

                msg = (f"✨ Prontinho! Copiei **{len(synced)}** comandos e forcei eles a existirem apenas neste servidor.\n"
                       f"Também varri o lixo global do Discord para evitar clones. Use logo os seus `/` e não me irrite! 💅")

            elif escopo == "global":
                # Sincroniza globalmente sem forçar em um servidor específico
                synced = await self.bot.tree.sync()
                msg = (f"🌍 Ugh... Sincronizei **{len(synced)}** comandos **globalmente**.\n"
                       f"Lembre-se: o Discord pode demorar até 1 hora pra atualizar isso para os plebeus em outros servidores! 💅")

            elif escopo == "limpar":
                # Zera a árvore local e a global
                self.bot.tree.clear_commands(guild=guild)
                await self.bot.tree.sync(guild=guild)

                self.bot.tree.clear_commands(guild=None)
                await self.bot.tree.sync(guild=None)

                msg = "🧹 Faxina completa! Apaguei todos os comandos locais e globais do cache do Discord. Estou zerada, chefe!"
                synced = [] # Só para não quebrar o log abaixo

            # Responde usando ctx.reply (que respeita o defer no hybrid_command)
            await ctx.reply(msg, ephemeral=True)
            logger.info(f"✨ Sincronização concluída com sucesso: {len(synced)} comandos afetados.")

        except discord.HTTPException as e:
            logger.warning(f"Erro HTTP ao sincronizar {guild.id}: {e}")
            await ctx.reply("⏳ O Discord está me limitando! Você tá fazendo isso rápido demais, b-baka!", ephemeral=True)

        except Exception as e:
            logger.error(f"Erro de sincronização em {guild.id}: {e}", exc_info=True)
            await ctx.reply("💢 Ah, ótimo! Deu um erro interno bizarro na hora de sincronizar. Vai olhar o terminal, eu não sou paga pra consertar código!", ephemeral=True)

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        # Captura erros antes do defer() acontecer
        if isinstance(error, commands.MissingPermissions):
            await ctx.reply("💢 Quem você pensa que é? Só a autoridade máxima do servidor pode me dar esse tipo de ordem! Hmph!!", ephemeral=True)
        else:
            logger.error(f"Erro não tratado no sync: {error}", exc_info=True)
            await ctx.reply("❌ Deu algum problema interno ao tentar executar a limpeza.", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))