import logging
import importlib
import traceback
import asyncio
import discord
from discord.ext import commands
from discord import app_commands

# IMPORTANTE: Importe o seu bot_config aqui! Ajuste o caminho conforme seu projeto.
# from core.config import bot_config 

logger = logging.getLogger('saka.cogs.reload')

class Developer(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _responder(self, ctx: commands.Context, mensagem: str = None, embed: discord.Embed = None):
        """Responde de forma efêmera no slash e normal no prefixo, suportando texto e embeds."""
        # Prevenção de limite de caracteres caso passe texto puro
        if mensagem and len(mensagem) > 2000:
            mensagem = mensagem[:1990] + "..."

        kwargs = {"ephemeral": True}
        if mensagem: kwargs["content"] = mensagem
        if embed: kwargs["embed"] = embed

        if ctx.interaction:
            if ctx.interaction.response.is_done():
                await ctx.interaction.followup.send(**kwargs)
            else:
                await ctx.interaction.response.send_message(**kwargs)
        else:
            # Fallback seguro para comandos de prefixo
            kwargs.pop("ephemeral", None)
            try:
                await ctx.reply(**kwargs)
            except discord.HTTPException as e:
                if e.code == 50035 or "message_reference" in str(e).lower():
                    await ctx.send(**kwargs)
                else:
                    raise e

    def _formatar_traceback(self, erro: Exception) -> str:
        """Extrai o traceback de forma segura para o Discord."""
        tb = "".join(traceback.format_exception(type(erro), erro, erro.__traceback__))
        tb = tb.replace("```", "'''").replace("`", "'")

        if len(tb) > 1000: # Reduzido para 1000 para caber com folga nos Embeds
            tb = tb[:1000] + "\n\n[... O erro era grande demais e foi cortado por segurança ...]"
        return tb

    async def _sincronizar_arvore(self, embed: discord.Embed):
        """Helper para tentar sincronizar a árvore e adicionar o status diretamente no Embed."""
        try:
            await self.bot.tree.sync()
            logger.warning("[RELOAD SYNC] Árvore sincronizada. Cuidado com Rate Limits do Discord!")
            embed.add_field(
                name="✨ Árvore Sincronizada", 
                value="Cache limpo e árvore de comandos atualizada globalmente.", 
                inline=False
            )
        except Exception as e:
            logger.error(f"[RELOAD SYNC ERROR] Falha ao sincronizar comandos: {e}", exc_info=True)
            embed.add_field(
                name="⚠️ Falha na Sincronização", 
                value="Recarreguei os módulos, mas a árvore falhou catastroficamente. Olha o console!", 
                inline=False
            )

    # ==========================================
    # COMANDO HÍBRIDO ÚNICO
    # ==========================================
    @commands.hybrid_command(name="reload", hidden=True, description="[DEV] Recarrega os módulos e configs da Saka.")
    @app_commands.describe(
        cog="Nome do módulo (ou 'all' para todos)",
        sync_tree="Força o sync da tree? CUIDADO COM RATE LIMITS! (Padrão: False)"
    )
    @app_commands.default_permissions(administrator=True)
    async def reload(self, ctx: commands.Context, cog: str, sync_tree: bool = False):
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        if not await self.bot.is_owner(ctx.author):
            raise commands.NotOwner("Apenas o dono do bot pode usar este comando.")

        executor = ctx.author.name
        current_ext = self.__module__
        
        # 1. Atualiza cache do Python 
        importlib.invalidate_caches()
        
        # 2. Atualiza Configurações de forma Assíncrona (Prevenção de I/O Blocking)
        # await asyncio.to_thread(bot_config.reload) # <-- DESCOMENTE QUANDO IMPORTAR O BOT_CONFIG
        
        logger.info(f"[RELOAD] Iniciado por {executor}. Alvo: '{cog}' | Sync: {sync_tree}")

        # --- LÓGICA: RECARREGAR TODOS ---
        if cog.lower() == "all":
            sucessos = 0
            falhas = []

            for ext in list(self.bot.extensions.keys()):
                if ext == current_ext:
                    continue 
                try:
                    await self.bot.reload_extension(ext)
                    sucessos += 1
                except Exception as e:
                    erro_real = getattr(e, 'original', e)
                    falhas.append(f"`{ext}`: {type(erro_real).__name__}")
                    logger.error(f"[RELOAD ERROR] Falha em '{ext}': {e}", exc_info=True)

            # Montagem do Embed de Resposta Múltipla
            cor = discord.Color.orange() if falhas else discord.Color.green()
            embed = discord.Embed(
                title="🔄 Recarga Múltipla Concluída",
                description=f"*Ufa...* Troquei de roupa e reiniciei **{sucessos}** módulos. (Ignorei a mim mesma! 😉)",
                color=cor
            )
            
            if falhas:
                embed.add_field(name="💢 Módulos Quebrados", value="\n".join(falhas), inline=False)

            if sync_tree:
                await self._sincronizar_arvore(embed)

            await self._responder(ctx, embed=embed)
            return

        # --- LÓGICA: RECARREGAR MÓDULO ESPECÍFICO ---
        
        # Correção do Edge Case: Usando startswith e slicing em vez de replace global
        cog_limpo = cog.replace("cog:", "").strip()
        if cog_limpo.startswith("cogs."):
            cog_limpo = cog_limpo[5:] # Remove apenas as 5 primeiras letras ("cogs.")
        
        cog_path = f"cogs.{cog_limpo}"

        if cog_path == current_ext:
            embed = discord.Embed(description="💢 B-Baka! Eu não posso recarregar a mim mesma enquanto conversamos!", color=discord.Color.red())
            await self._responder(ctx, embed=embed)
            return

        # Tenta Reload
        try:
            await self.bot.reload_extension(cog_path)
            
            embed = discord.Embed(
                title="✅ Módulo Atualizado",
                description=f"Tá, tá... Recarreguei o módulo `{cog_path}` e as configurações.",
                color=discord.Color.green()
            )
            if sync_tree:
                await self._sincronizar_arvore(embed)
                
            await self._responder(ctx, embed=embed)
            logger.info(f"[RELOAD SUCESSO] '{cog_path}' recarregado.")
            return

        except commands.ExtensionNotLoaded:
            logger.info(f"[LOAD AUTOMÁTICO] '{cog_path}' não estava carregado. Tentando load...")
            pass # Passa para o bloco de Load
            
        except Exception as e:
            await self._lidar_erro_extensao(ctx, cog_path, e, acao="atualizar")
            return

        # Tenta Load (se Reload não achou o módulo ativado)
        try:
            await self.bot.load_extension(cog_path)
            
            embed = discord.Embed(
                title="🆕 Novo Módulo Ativado",
                description=f"*Olha só...* Detectei que `{cog_path}` é novinho em folha e carreguei ele!",
                color=discord.Color.blue()
            )
            if sync_tree:
                await self._sincronizar_arvore(embed)
                
            await self._responder(ctx, embed=embed)
            logger.info(f"[LOAD SUCESSO] Novo módulo '{cog_path}' ativado.")
            
        except Exception as e:
            await self._lidar_erro_extensao(ctx, cog_path, e, acao="carregar novo módulo")

    async def _lidar_erro_extensao(self, ctx: commands.Context, cog_path: str, e: Exception, acao: str):
        """Helper para tratar e formatar erros específicos de Load/Reload utilizando Embeds."""
        embed = discord.Embed(title=f"❌ Falha ao {acao}", color=discord.Color.red())
        
        if isinstance(e, commands.ExtensionNotFound):
            embed.description = f"🔍 Procurei em todo lugar e não achei nenhum arquivo para `{cog_path}`."
            
        elif isinstance(e, commands.NoEntryPointError):
            embed.description = f"💢 B-Baka! Esqueceu a função `async def setup(bot):` no final de `{cog_path}`!"
            
        elif isinstance(e, commands.ExtensionFailed):
            erro_real = getattr(e, 'original', e)
            tb = self._formatar_traceback(erro_real)
            embed.description = f"B-Baka! Seu código quebrou ao tentar mexer em `{cog_path}`!"
            embed.add_field(name="Traceback", value=f"```py\n{tb}\n```", inline=False)
            logger.error(f"[FALHA CRÍTICA] Erro interno ao {acao} '{cog_path}': {erro_real}", exc_info=True)
            
        else:
            tb = self._formatar_traceback(e)
            embed.description = f"Ocorreu um erro bizarro que nem eu entendi ao {acao} `{cog_path}`."
            embed.add_field(name="Detalhes", value=f"```py\n{tb}\n```", inline=False)
            logger.error(f"[ERRO IMPREVISTO] Instabilidade em '{cog_path}': {e}", exc_info=True)
            
        await self._responder(ctx, embed=embed)

    # ==========================================
    # AUTOCOMPLETE
    # ==========================================
    @reload.autocomplete("cog")
    async def reload_autocomplete(self, interaction: discord.Interaction, current: str):
        if not await interaction.client.is_owner(interaction.user):
            return []

        choices = [app_commands.Choice(name="all", value="all")]
        
        for ext in self.bot.extensions.keys():
            if ext == self.__module__:
                continue
                
            ext_limpo = ext.replace("cogs.", "")
            if current.lower() in ext_limpo.lower():
                choices.append(app_commands.Choice(name=ext_limpo, value=ext_limpo))
                if len(choices) == 25: 
                    break

        return choices

    # ==========================================
    # TRATAMENTO DE ERROS DE PERMISSÃO/ARGUMENTO
    # ==========================================
    @reload.error
    async def reload_error(self, ctx: commands.Context, error: commands.CommandError):
        executor = ctx.author.name
        embed = discord.Embed(color=discord.Color.red())
        
        if isinstance(error, commands.NotOwner):
            logger.warning(f"[RELOAD NEGADO] Usuário não autorizado '{executor}' tentou usar o comando.")
            embed.description = "💢 Tira as patas daí! Só o meu criador pode mexer nas minhas engrenagens internas! Hmph!"
        elif isinstance(error, commands.MissingRequiredArgument):
            embed.description = "💢 B-baka! Me diz qual módulo eu devo recarregar ou escreve `all`!"
        else:
            logger.error(f"[RELOAD ERRO DESCONHECIDO] {error}", exc_info=True)
            embed.title = "❌ Erro Interno"
            embed.description =