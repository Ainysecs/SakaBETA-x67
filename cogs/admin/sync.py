import logging
from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.admin')

class SakaCoreAdmin(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _responder(self, ctx: commands.Context, mensagem: str):
        """
        Função auxiliar para garantir que mensagens efêmeras funcionem 
        corretamente com / e evitar bugs se chamado por ! (prefixo).
        """
        if ctx.interaction:
            # Se for Slash Command, responde efêmero
            await ctx.interaction.followup.send(mensagem, ephemeral=True)
        else:
            # Se for Prefixo (!), responde no chat normal 
            await ctx.reply(mensagem)

    # 1. COMANDO PRINCIPAL ÚNICO
    @commands.hybrid_command(name="sync", hidden=True, description="Painel de controle da árvore de comandos da Saka.")
    @app_commands.describe(escopo="Escolha o modo de manutenção da árvore de comandos")
    @commands.has_permissions(administrator=True) 
    async def sync(self, ctx: commands.Context, escopo: Literal["local", "global", "clear"]):
        """
        O uso do Literal obriga o Discord a criar um menu dropdown (gaveta)
        dentro do comando /sync, mantendo o menu geral limpo.
        """
        # Só pode "defer" efêmero se a chamada for uma Interação (Slash)
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        try:
            # Chama a função correspondente ao escopo escolhido
            if escopo == "local":
                await self._sync_local(ctx)
            elif escopo == "global":
                await self._sync_global(ctx)
            elif escopo == "clear":
                await self._sync_clear(ctx)
                
        except Exception as e:
            await self._handle_sync_error(ctx, e, escopo)

    # --- FUNÇÕES INTERNAS ---

    async def _sync_local(self, ctx: commands.Context):
        guild = ctx.guild
        if not guild:
            return await self._responder(ctx, "❌ B-baka! Eu só posso sincronizar coisas dentro de um servidor!")

        logger.info(f"🔄 Sincronização 'LOCAL' iniciada em: {guild.name} ({guild.id})")
        
        # Copia os comandos da memória global para a árvore local deste servidor e sincroniza
        self.bot.tree.copy_global_to(guild=guild)
        synced = await self.bot.tree.sync(guild=guild)

        msg = (f"✨ Prontinho! Copiei **{len(synced)}** comandos e forcei eles a existirem apenas neste servidor.\n"
               f"Use logo os seus comandos com `/` e não me irrite! 💅")
        await self._responder(ctx, msg)

    async def _sync_global(self, ctx: commands.Context):
        logger.info("🔄 Sincronização 'GLOBAL' iniciada.")
        synced = await self.bot.tree.sync()

        msg = (f"🌍 Ugh... Sincronizei **{len(synced)}** comandos **globalmente**.\n"
               f"Lembre-se: o Discord pode demorar até 1 hora pra atualizar isso para os plebeus em outros servidores! 💅")
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        guild = ctx.guild
        logger.info(f"🔄 Sincronização 'CLEAR' iniciada em: {guild.name if guild else 'DM'}")
        
        # Zera o servidor atual
        if guild:
            self.bot.tree.clear_commands(guild=guild)
            await self.bot.tree.sync(guild=guild)

        # Zera a árvore global inteira
        self.bot.tree.clear_commands(guild=None)
        await self.bot.tree.sync(guild=None)

        msg = ("🧹 Faxina completa! Apaguei todos os comandos locais e globais do cache do Discord.\n\n"
               "**⚠️ AVISO IMPORTANTE DA SAKA:** Eu literalmente apaguei minha própria memória. "
               "**Você PRECISA reiniciar o meu bot no terminal agora** para que eu recarregue o código e lembre dos comandos de novo, baka!")
        await self._responder(ctx, msg)


    # --- TRATAMENTO DE ERROS ---

    async def _handle_sync_error(self, ctx: commands.Context, error: Exception, escopo: str):
        if isinstance(error, discord.HTTPException):
            logger.warning(f"Erro HTTP ao sincronizar ({escopo}): {error}")
            await self._responder(ctx, "⏳ O Discord está me limitando! Você tá fazendo isso rápido demais, b-baka!")
        else:
            logger.error(f"Erro de sincronização ({escopo}): {error}", exc_info=True)
            await self._responder(ctx, "💢 Ah, ótimo! Deu um erro interno bizarro na hora de sincronizar. Vai olhar o terminal!")

    @sync.error
    async def sync_error(self, ctx: commands.Context, error: commands.CommandError):
        # Erro de permissão
        if isinstance(error, commands.MissingPermissions):
            # O tratamento de erro não usou defer, então não passamos pelo _responder. 
            msg = "💢 Quem você pensa que é? Só a autoridade máxima do servidor pode me dar esse tipo de ordem! Hmph!!"
            if ctx.interaction:
                await ctx.interaction.response.send_message(msg, ephemeral=True)
            else:
                await ctx.reply(msg)
            
        # Erro de argumento faltando (ex: apenas digitar "!sync")
        elif isinstance(error, commands.MissingRequiredArgument):
            msg = "💢 B-baka! Você precisa me dizer o que sincronizar! Use `!sync local`, `!sync global` ou `!sync clear`."
            if ctx.interaction:
                await ctx.interaction.response.send_message(msg, ephemeral=True)
            else:
                await ctx.reply(msg)
            
        # Outros erros
        else:
            logger.error(f"Erro não tratado no sync: {error}", exc_info=True)
            msg = "❌ Deu algum problema interno bizarro."
            if ctx.interaction:
                await ctx.interaction.response.send_message(msg, ephemeral=True)
            else:
                await ctx.reply(msg)

async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
