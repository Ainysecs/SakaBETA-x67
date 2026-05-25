import logging
import discord
from discord.ext import commands
from discord import app_commands

logger = logging.getLogger('saka.cogs.reload')

class Developer(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _responder(self, ctx: commands.Context, mensagem: str):
        """Helper para responder ephemeral no slash e normal no prefixo."""
        if ctx.interaction:
            await ctx.interaction.followup.send(mensagem, ephemeral=True)
        else:
            await ctx.reply(mensagem)

    # ==========================================
    # COMANDO HÍBRIDO ÚNICO
    # ==========================================
    @commands.hybrid_command(name="reload", hidden=True, description="[DEV] Recarrega os módulos da Saka.")
    @app_commands.describe(cog="Nome do módulo (ou 'all' para todos)")
    @commands.is_owner()
    async def reload(self, ctx: commands.Context, cog: str = "all"):
        
        # Defer apenas se for Slash Command
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        current_ext = self.__module__  # Autodetecta o caminho atual ('cogs.admin.reload')

        try:
            if cog.lower() == "all":
                extensions = list(self.bot.extensions.keys())
                reloaded_count = 0

                for ext in extensions:
                    if ext == current_ext:
                        continue  # Pula a si mesmo
                    
                    await self.bot.reload_extension(ext)
                    reloaded_count += 1
                
                msg = f"🔄 *Ufa...* Troquei de roupa e reiniciei **{reloaded_count}** módulos. (Ignorei a mim mesma para não quebrar nossa conversa! 😉)"
            
            else:
                cog_path = f"cogs.{cog}" if not cog.startswith("cogs.") else cog
                
                # Impede o reload manual deste arquivo específico
                if cog_path == current_ext:
                    await self._responder(ctx, "💢 B-Baka! Eu não posso recarregar a mim mesma enquanto conversamos, senão eu quebro! Não faça isso!")
                    return

                await self.bot.reload_extension(cog_path)
                msg = f"✅ Tá, tá... Recarreguei o módulo `{cog_path}`. Satisfeito, seu nerd? 🙄"

            await self._responder(ctx, msg)
            logger.info(f"🔄 Reload concluído: {cog} por {ctx.author.name}")

        except Exception as e:
            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro ao tentar carregar `{cog}`:\n```py\n{e}\n```"
            await self._responder(ctx, error_msg)
            logger.error(f"Erro de reload no módulo {cog}: {e}")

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

        return choices[:25]

    # ==========================================
    # TRATAMENTO DE ERROS
    # ==========================================
    @reload.error
    async def reload_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.NotOwner):
            if ctx.interaction:
                await ctx.interaction.response.send_message(
                    "💢 Tira as mãos daí! Só o meu criador pode mexer nas minhas configurações internas!",
                    ephemeral=True
                )
            else:
                pass
        else:
            logger.error(f"Erro no reload: {error}", exc_info=True)
            msg = "❌ Ocorreu um erro ao processar o comando de desenvolvedor."
            
            if ctx.interaction:
                if getattr(ctx.interaction.response, 'is_done', lambda: False)():
                    await ctx.interaction.followup.send(msg, ephemeral=True)
                else:
                    await ctx.interaction.response.send_message(msg, ephemeral=True)
            else:
                await ctx.reply(msg)

async def setup(bot: commands.Bot):
    await bot.add_cog(Developer(bot))
