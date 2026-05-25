import logging
import sys
import importlib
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
    @commands.hybrid_command(name="reload", hidden=True, description="[DEV] Recarrega os módulos da Saka.")
    @app_commands.describe(cog="Nome do módulo (ou 'all' para todos)")
    @commands.is_owner()
    async def reload(self, ctx: commands.Context, cog: str = "all"):
        
        # Defer apenas se for Slash Command para evitar timeout do Discord
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        current_ext = self.__module__  # Autodetecta o caminho atual
        
        # Força o Python a limpar o cache do sistema de arquivos do HD
        importlib.invalidate_caches()
        
        # Variável de controle para apontar o culpado exato em caso de erro
        modulo_foco = cog 

        try:
            if cog.lower() == "all":
                extensions = list(self.bot.extensions.keys())
                reloaded_count = 0

                for ext in extensions:
                    if ext == current_ext:
                        continue  # Pula a si mesmo
                    
                    modulo_foco = ext
                    
                    # Força o interpretador do Python a recompilar o arquivo alterado
                    if ext in sys.modules:
                        importlib.reload(sys.modules[ext])
                    
                    await self.bot.reload_extension(ext)
                    reloaded_count += 1
                
                msg = f"🔄 *Ufa...* Troquei de roupa e reiniciei **{reloaded_count}** módulos de uma vez. (E óbvio que ignorei a mim mesma para não quebrar nossa conversa! 😉)"
            
            else:
                # Remove o "cog:" e espaços extras que o Discord/Autocomplete enfiam por bug
                cog_limpo = cog.replace("cog:", "").strip()

                # Ajusta o prefixo 'cogs.' automaticamente se esquecer de digitar usando a string limpa
                cog_path = f"cogs.{cog_limpo}" if not cog_limpo.startswith("cogs.") else cog_limpo
                modulo_foco = cog_path
                
                # Impede o reload manual deste arquivo específico para evitar morte lógica
                if cog_path == current_ext:
                    await self._responder(ctx, "💢 B-Baka! Eu não posso recarregar a mim mesma enquanto conversamos, senão eu desmaio no meio da frase! Não faça isso!")
                    return

                # Força o interpretador do Python a recompilar o arquivo do módulo específico
                if cog_path in sys.modules:
                    importlib.reload(sys.modules[cog_path])

                # Atualiza o estado da extensão dentro do discord.py
                await self.bot.reload_extension(cog_path)
                msg = f"✅ Tá, tá... Recarreguei o módulo `{cog_path}`. Satisfeito, seu nerd? 🙄"

            await self._responder(ctx, msg)
            logger.info(f"🔄 Reload concluído: {cog} por {ctx.author.name}")

        except commands.ExtensionNotLoaded:
            await self._responder(ctx, f"💢 Esse módulo `{modulo_foco}` sequer foi carregado ainda! Não tente adivinhar nomes! Hmph!")
        
        except commands.ExtensionNotFound:
            await self._responder(ctx, f"🔍 Procurei em todo o projeto e não achei nenhum módulo chamado `{modulo_foco}`. Digitou certo?")
        
        except commands.ExtensionFailed as e:
            # Captura a falha do discord.py e expõe o erro original (ex: SyntaxError crú)
            erro_real = e.original if hasattr(e, 'original') else e
            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro grotesco ao tentar mexer em `{modulo_foco}`:\n```py\n{erro_real}\n```"
            await self._responder(ctx, error_msg)
            logger.error(f"Falha crítica de inicialização em {modulo_foco}: {e}", exc_info=True)
            
        except Exception as e:
            # Pega erros de compilação disparados diretamente pelo importlib.reload
            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro grotesco ao tentar mexer em `{modulo_foco}`:\n```py\n{e}\n```"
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
