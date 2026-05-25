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
        Inclui contingência para oscilações de rede (Erro 50035).
        """
        if ctx.interaction:
            # Se for Slash Command, responde efêmero de forma segura
            await ctx.interaction.followup.send(mensagem, ephemeral=True)
        else:
            # Se for Prefixo (!), tenta responder mencionando a mensagem original.
            # Se a conexão oscilou ou a mensagem sumiu, envia direto no chat sem quebrar.
            try:
                await ctx.reply(mensagem)
            except discord.HTTPException as e:
                if e.code == 50035 or "message_reference" in str(e).lower():
                    await ctx.send(mensagem)
                else:
                    raise e

    # 1. COMANDO PRINCIPAL ÚNICO
    @commands.hybrid_command(name="sync", hidden=True, description="Painel de controle da árvore de comandos da Saka.")
    @app_commands.describe(escopo="Escolha o modo de manutenção da árvore de comandos")
    @commands.has_permissions(administrator=True) 
    async def sync(self, ctx: commands.Context, escopo: Literal["local", "global", "clear", "check"]):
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
            elif escopo == "check":
                await self._sync_check(ctx)
                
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
               f"Lembre-se: o Discord pode demorar até 1 hora pra atualizar isso para os plebeus in outros servidores! 💅")
        await self._responder(ctx, msg)

    async def _sync_clear(self, ctx: commands.Context):
        guild = ctx.guild
        logger.info(f"🔄 Sincronização 'CLEAR' iniciada em: {guild.name if guild else 'DM'}")
        
        current_ext = self.__module__  # Autodetecta cogs.admin.sync
        reload_ext = "cogs.admin.re-load"  # Aponta EXATAMENTE para o arquivo
        
        # 1. Zera o servidor atual e força o Discord a engolir a árvore vazia
        if guild:
            self.bot.tree.clear_commands(guild=guild)
            await self.bot.tree.sync(guild=guild)

        # 2. Zera a árvore global e apaga o cache fantasma do Discord
        self.bot.tree.clear_commands(guild=None)
        await self.bot.tree.sync(guild=None)

        # 3. Preserva os comandos vitais de manutenção reinjetando-os no cache limpo
        try:
            # Mantém o próprio comando de sync ativo
            await self.bot.reload_extension(current_ext)
            
            # Força o carregamento exato do seu arquivo re-load
            try:
                await self.bot.reload_extension(reload_ext)
            except commands.ExtensionNotLoaded:
                await self.bot.load_extension(reload_ext)
            
            logger.info("🧠 Módulos vitais de manutenção (sync / re-load) preservados com sucesso.")
        except Exception as e:
            logger.error(f"Erro ao tentar re-injetar comandos vitais no clear: {e}")

        # 4. Sincroniza a árvore global NOVAMENTE
        await self.bot.tree.sync(guild=None)

        msg = ("🧹 Faxina completa! Apaguei todos os comandos antigos do cache do Discord.\n\n"
               "**✨ FERRAMENTAS PRESERVADAS:** Eu mantive meus comandos de `/sync` e `/reload` ativos na memória. "
               "Você **NÃO** precisa me reiniciar no terminal! Basta usar `/reload all` (ou `!reload`) agora para que eu "
               "recarregue todos os outros módulos de uma vez só! 💅")
        await self._responder(ctx, msg)

    async def _sync_check(self, ctx: commands.Context):
        logger.info("🔍 Verificação da árvore global solicitada.")
        
        # Faz a requisição direta à API do Discord para puxar os comandos reais registrados
        tree_commands = await self.bot.tree.fetch_commands(guild=None)
        nomes = [f"`/{cmd.name}`" for cmd in tree_commands]
        
        if nomes:
            msg = f"🔍 **Comandos atualmente registrados na árvore global do Discord:**\n" + ", ".join(nomes)
        else:
            msg = "🔍 **A árvore global do Discord está 100% vazia!** Nossos comandos limpos foram desativados com sucesso. 🧹"
            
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
        # Helper interno para responder erros com segurança contra oscilações de rede
        async def _erro_seguro(texto_erro: str):
            if ctx.interaction:
                await ctx.interaction.response.send_message(texto_erro, ephemeral=True)
            else:
                try:
                    await ctx.reply(texto_erro)
                except discord.HTTPException:
                    await ctx.send(texto_erro)

        # Erro de permissão
        if isinstance(error, commands.MissingPermissions):
            await _erro_seguro("💢 Quem você pensa que é? Só a autoridade máxima do servidor pode me dar esse tipo de ordem! Hmph!!")
            
        # Erro de argumento faltando (ex: apenas digitar "!sync")
        elif isinstance(error, commands.MissingRequiredArgument):
            await _erro_seguro("💢 B-baka! Você precisa me dizer o que sincronizar! Use `!sync local`, `!sync global`, `!sync clear` ou `!sync check`.")
            
        # Outros erros
        else:
            logger.error(f"Erro não tratado no sync: {error}", exc_info=True)
            await _erro_seguro("❌ Deu algum problema interno bizarro.")


async def setup(bot: commands.Bot):
    await bot.add_cog(SakaCoreAdmin(bot))
