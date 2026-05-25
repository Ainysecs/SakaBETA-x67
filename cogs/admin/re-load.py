import logging
import discord
from discord.ext import commands
from discord import app_commands

logger = logging.getLogger('saka.cogs.reload')

class Developer(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _responder(self, ctx: commands.Context, mensagem: str):
        """
        Helper para responder ephemeral no slash e normal no prefixo.
        INCLUI: Proteção absoluta contra internet oscilando (Erro 50035).
        """
        if ctx.interaction:
            # Garante que não vai dar erro se já tiver sido respondido/deferido
            if ctx.interaction.response.is_done():
                await ctx.interaction.followup.send(mensagem, ephemeral=True)
            else:
                await ctx.interaction.response.send_message(mensagem, ephemeral=True)
        else:
            try:
                await ctx.reply(mensagem)
            except discord.HTTPException as e:
                # Se a mensagem original foi apagada ou a net engasgou, manda sem referência
                if e.code == 50035 or "message_reference" in str(e).lower():
                    await ctx.send(mensagem)
                else:
                    raise e

    # ==========================================
    # COMANDO HÍBRIDO ÚNICO
    # ==========================================
    @commands.hybrid_command(name="reload", hidden=True, description="[DEV] Recarrega (ou carrega) os módulos da Saka.")
    @app_commands.describe(cog="Nome do módulo (ou 'all' para todos)")
    @commands.is_owner()
    async def reload(self, ctx: commands.Context, cog: str = "all"):
        
        # Defer apenas se for Slash Command para evitar timeout do Discord
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        current_ext = self.__module__  # Autodetecta o caminho atual

        try:
            if cog.lower() == "all":
                extensions = list(self.bot.extensions.keys())
                reloaded_count = 0

                for ext in extensions:
                    if ext == current_ext:
                        continue  # Pula a si mesmo para não cortar a própria cabeça lkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkkk
                    
                    await self.bot.reload_extension(ext)
                    reloaded_count += 1
                
                msg = f"🔄 *Ufa...* Troquei de roupa e reiniciei **{reloaded_count}** módulos de uma vez. (E óbvio que ignorei a mim mesma para não quebrar nossa conversa! 😉)"
            
            else:
                # Remove o "cog:" e espaços extras que o Discord/Autocomplete enfiam por bug
                cog_limpo = cog.replace("cog:", "").strip()

                # Ajusta o prefixo 'cogs.' automaticamente se esquecer de digitar usando a string limpa
                cog_path = f"cogs.{cog_limpo}" if not cog_limpo.startswith("cogs.") else cog_limpo
                
                # Impede o reload manual deste arquivo específico para evitar suicídio lógicokkkkkkkkkkkkkkkkkkkkkkkk
                if cog_path == current_ext:
                    await self._responder(ctx, "fake_suicide") # Apenas uma marcação caso use interna
                    await self._responder(ctx, "PROT")
                    return

                # Correção do fluxo real com a nova string limpa:
                if cog_path == current_ext:
                    await self._responder(ctx, "💢 B-Baka! Eu não posso recarregar a mim mesma enquanto conversamos, senão eu desmaio no meio da frase! Não faça isso!")
                    return

                try:
                    # Tenta recarregar o módulo normalmente
                    await self.bot.reload_extension(cog_path)
                    msg = f"✅ Tá, tá... Recarreguei o módulo `{cog_path}`. Satisfeito, seu nerd? 🙄"
                except commands.ExtensionNotLoaded:
                    # Se o módulo for NOVO e ainda não estiver na memória, ele carrega ao invés de dar erro.
                    await self.bot.load_extension(cog_path)
                    msg = f"✨ Oho! Parece que você criou um arquivo novo! Carreguei o módulo `{cog_path}` pela primeira vez com sucesso! 💅"

            await self._responder(ctx, msg)
            logger.info(f"🔄 Reload/Load concluído: {cog} por {ctx.author.name}")

        except Exception as e:
            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro grotesco ao tentar mexer em `{cog}`:\n```py\n{e}\n```"
            await self._responder(ctx, error_msg)
            logger.error(f"Erro de reload/load no módulo {cog}: {e}")

    # ==========================================
    # AUTOCOMPLETE
    # ==========================================
    @reload.autocomplete("cog")
    async def reload_autocomplete(self, interaction: discord.Interaction, current: str):
        if not await interaction.client.is_owner(interaction.user):
            return []

        current_ext = self.__module__
        
        # Filtra as extensões para JÁ EXCLUIR este próprio módulo da lista de sugestões
        extensions = [
            ext.replace("cogs.", "") 
            for ext in self.bot.extensions.keys() 
            if ext != current_ext
        ]
        
        choices = [app_commands.Choice(name="all", value="all")]
        for ext in extensions:
            if current.lower() in ext.lower():
                choices.append(app_commands.Choice(name=ext, value=ext))

        # O Discord limita a 25 opções no autocomplete
        return choices[:25]

    # ==========================================
    # TRATAMENTO DE ERROS
    # ==========================================
    @reload.error
    async def reload_error(self, ctx: commands.Context, error: commands.CommandError):
        # Helper de contingência interno igual ao do sync
        async def _erro_seguro(texto_erro: str):
            if ctx.interaction:
                # Usa followup se o defer já tiver passado, ou response direto
                if ctx.interaction.response.is_done():
                    await ctx.interaction.followup.send(texto_erro, ephemeral=True)
                else:
                    await ctx.interaction.response.send_message(texto_erro, ephemeral=True)
            else:
                try:
                    await ctx.reply(texto_erro)
                except discord.HTTPException:
                    await ctx.send(texto_erro)

        if isinstance(error, commands.NotOwner):
            await _erro_seguro("💢 Tira as patas daí! Só o meu criador pode mexer nas minhas engrenagens e configurações internas! Hmph!")
            
        elif isinstance(error, commands.MissingRequiredArgument):
            await _erro_seguro("💢 B-baka! Me diz qual módulo eu devo recarregar ou escreve `all`!")
            
        else:
            logger.error(f"Erro no comando reload: {error}", exc_info=True)
            await _erro_seguro("❌ Ocorreu um erro interno horrível ao processar o comando de desenvolvedor. Olha o console.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Developer(bot))
