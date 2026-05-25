import logging
import sys
import importlib
import traceback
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
    # COMANDO HÍBRIDO ÚNICO
    # ==========================================
    @commands.hybrid_command(name="reload", hidden=True, description="[DEV] Recarrega os módulos da Saka.")
    @app_commands.describe(cog="Nome do módulo (ou 'all' para todos)")
    @commands.is_owner()
    async def reload(self, ctx: commands.Context, cog: str = "all"):
        
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        current_ext = self.__module__
        importlib.invalidate_caches()
        modulo_foco = cog 

        try:
            if cog.lower() == "all":
                extensions = list(self.bot.extensions.keys())
                reloaded_count = 0

                for ext in extensions:
                    if ext == current_ext:
                        continue 
                    
                    modulo_foco = ext
                    await self.bot.reload_extension(ext)
                    reloaded_count += 1
                
                msg = f"🔄 *Ufa...* Troquei de roupa e reiniciei **{reloaded_count}** módulos de uma vez. (E óbvio que ignorei a mim mesma para não quebrar nossa conversa! 😉)"
            
            else:
                cog_limpo = cog.replace("cog:", "").strip()
                cog_path = f"cogs.{cog_limpo}" if not cog_limpo.startswith("cogs.") else cog_limpo
                modulo_foco = cog_path
                
                if cog_path == current_ext:
                    await self._responder(ctx, "`💢 B-Baka! Eu não posso recarregar a mim mesma enquanto conversamos, senão eu desmaio no meio da frase! Não faça isso!`")
                    return

                await self.bot.reload_extension(cog_path)
                msg = f"✅ Tá, tá... Recarreguei o módulo `{cog_path}`. Satisfeito, seu nerd? 🙄"

            await self._responder(ctx, msg)
            logger.info(f"🔄 Reload concluído: {cog} por {ctx.author.name}")

        except commands.ExtensionNotLoaded:
            await self._responder(ctx, f"💢 Esse módulo `{modulo_foco}` sequer foi carregado ainda! Não tente adivinhar nomes! Hmph!")
        
        except commands.ExtensionNotFound:
            await self._responder(ctx, f"🔍 Procurei em todo o projeto e não achei nenhum módulo chamado `{modulo_foco}`. Digitou certo?")
        
        except commands.ExtensionFailed as e:
            # Captura a falha e extrai o traceback real
            erro_real = e.original if hasattr(e, 'original') else e
            tb = "".join(traceback.format_exception(type(erro_real), erro_real, erro_real.__traceback__))
            
            # Corta o texto se passar do limite do Discord (2000 chars)
            if len(tb) > 1700:
                tb = tb[:1700] + "\n\n[... O erro era grande demais e foi cortado por segurança ...]"

            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro grotesco ao tentar mexer em `{modulo_foco}`:\n```py\n{tb}\n```"
            await self._responder(ctx, error_msg)
            logger.error(f"Falha crítica de inicialização em {modulo_foco}: {e}", exc_info=True)
            
        except Exception as e:
            # Fallback para qualquer outro erro imprevisto
            tb = "".join(traceback.format_exception(type(e), e, e.__traceback__))
            if len(tb) > 1700:
                tb = tb[:1700] + "\n\n[... Erro cortado por segurança ...]"

            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro grotesco ao tentar mexer em `{modulo_foco}`:\n```py\n{tb}\n```"
            await self._responder(ctx, error_msg)
            logger.error(f"Erro de reload no módulo {modulo_foco}: {e}", exc_info=True)

    # ==========================================
    # AUTOCOMPLETE
    # ==========================================
    @reload.autocomplete("cog")
    async def reload_autocomplete(self, interaction: discord.Interaction, current: str):
        if not await interaction.client.is_owner(interaction.user):
            return []

        current_ext = self.__module__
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
    # TRATAMENTO DE ERROS DE PERMISSÃO/ARGUMENTO
    # ==========================================
    @reload.error
    async def reload_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.NotOwner):
            await self._responder(ctx, "💢 Tira as patas daí! Só o meu criador pode mexer nas minhas engrenagens e configurações internas! Hmph!")
        elif isinstance(error, commands.MissingRequiredArgument):
            await self._responder(ctx, "💢 B-baka! Me diz qual módulo eu devo recarregar ou escreve `all`!")
        else:
            logger.error(f"Erro no comando reload: {error}", exc_info=True)
            await self._responder(ctx, "❌ Ocorreu um erro interno horrível ao processar o comando de desenvolvedor. Olha o console.")

async def setup(bot: commands.Bot):
    await bot.add_cog(Developer(bot))
