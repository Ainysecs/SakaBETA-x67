import logging
import discord
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # === O SEGURO DE VIDA: COMANDO POR PREFIXO ===
    # hidden=True esconde este comando se alguém digitar !help
    # aqui é usado !sync justamente se os Slash Commands não estiverem online.
    @commands.command(name="sync", hidden=True, description="Sincroniza os comandos slash (Emergência/Manual)")
    @commands.has_permissions(manage_guild=True) # Apenas administradores do servidor podem usar
    async def prefix_sync(self, ctx: commands.Context):

        # ctx.typing() faz aparecer "Saka está digitando..." no chat
        async with ctx.typing():
            guild = ctx.guild

            try:
                logger.info(f"🔄 Sincronização manual iniciada em: {guild.name} ({guild.id})")

                # Puxa os comandos da árvore (tree) e injeta no servidor atual
                self.bot.tree.copy_global_to(guild=guild)
                comandos = await self.bot.tree.sync(guild=guild)

                count = len(comandos)

                # === PERSONALIDADE DA SAKA ===
                if count == 0:
                    msg = "🙄 Hmph! Eu sincronizei, mas não encontrei nenhum comando novo pra registrar. Me fez trabalhar à toa..."
                else:
                    msg = f"✨ Prontinho, seu chato! Sincronizei **{count}** comando(s) neste servidor.\nUse logo os seus `/` e não me peça pra fazer isso de novo tão cedo! 💅"

                # Usamos ctx.reply para ela responder marcando a mensagem de quem pediu
                await ctx.reply(msg)
                logger.info(f"✨ Sincronização concluída em {guild.name}: {count} comandos.")

            except discord.HTTPException as e:
                logger.warning(f"Erro HTTP ao sincronizar {guild.id}: {e}")
                await ctx.reply("⏳ O Discord está me limitando! Você tá fazendo isso rápido demais, b-baka!")

            except Exception as e:
                logger.error(f"Erro de sincronização em {guild.id}: {e}", exc_info=True)
                await ctx.reply("💢 Ah, ótimo! Deu um erro interno bizarro na hora de sincronizar. Vai olhar o terminal, eu não sou paga pra consertar código!")

    # === TRATAMENTO DE ERROS DO COMANDO ===
    @prefix_sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        # Se um usuário comum tentar dar !sync, ela dá o fora nele
        if isinstance(error, commands.MissingPermissions):
            await ctx.reply("💢 Quem você pensa que é? Só a autoridade máxima do servidor pode me dar esse tipo de ordem! Hmph!!")
        else:
            logger.error(f"Erro não tratado no !sync: {error}", exc_info=True)
            await ctx.reply("❌ Deu algum problema ao executar isso...")

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
