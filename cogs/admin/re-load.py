import logging
import importlib
import traceback
import asyncio
import discord
from discord.ext import commands
from discord import app_commands

# Importa o bot_config atualizado (Dot Notation) da raiz
from config.config import bot_config 

logger = logging.getLogger('saka.cogs.reload')

class Developer(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Define o idioma base para este Cog (Fácil de alterar depois)
        self.idioma_base = "pt_br"

    def _get_loc(self):
        """Helper inteligente com fallback para o idioma padrão (pt_br)."""
        # 1. Tenta buscar o idioma selecionado
        loc = bot_config.get(f"locales.{self.idioma_base}.admin.reload")
        
        # 2. Se o arquivo daquele idioma não existir, tenta puxar o padrão
        if not loc and self.idioma_base != "pt_br":
            logger.warning(f"⚠️ Tradução não encontrada para '{self.idioma_base}'. Usando fallback para 'pt_br'.")
            loc = bot_config.get("locales.pt_br.admin.reload")

        # 3. Se nem o pt_br existir, retorna dicionário vazio para usar as strings hardcoded no código
        if not loc:
            logger.error("❌ JSON de tradução padrão (pt_br) não encontrado!")
            return {}
            
        return loc

    async def _responder(self, ctx: commands.Context, mensagem: str = None, embed: discord.Embed = None):
        """Responde de forma efêmera no slash e normal no prefixo, suportando texto e embeds."""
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

        if len(tb) > 1000:
            tb = tb[:1000] + "\n\n[... O erro era grande demais e foi cortado por segurança ...]"
        return tb

    # ==========================================
    # COMANDO HÍBRIDO ÚNICO
    # ==========================================
    @commands.hybrid_command(name="reload", hidden=True, description="[DEV] Recarrega os módulos e configs da Saka.")
    @app_commands.describe(cog="Nome do módulo (ou 'all' para todos)")
    @app_commands.default_permissions(administrator=True)
    async def reload(self, ctx: commands.Context, cog: str):
        if ctx.interaction:
            await ctx.interaction.response.defer(ephemeral=True)
        else:
            await ctx.typing()

        if not await self.bot.is_owner(ctx.author):
            raise commands.NotOwner("NotOwner") # Força para cair no handler de erros

        # Chama o ajudante de traduções (Dot Notation com Fallback)
        loc = self._get_loc()

        executor = ctx.author.name
        current_ext = self.__module__

        # 1. Atualiza cache de imports do Python 
        importlib.invalidate_caches()

        # 2. Atualiza Configurações via Thread separada (Protege o Event Loop)
        await asyncio.to_thread(bot_config.reload)

        logger.info(f"[RELOAD] Iniciado por {executor}. Alvo: '{cog}'")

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

            cor = discord.Color.orange() if falhas else discord.Color.green()
            embed = discord.Embed(
                title="🔄 Recarga Múltipla",
                description=loc.get("all_success", "Módulos recarregados: {sucessos}").format(sucessos=sucessos),
                color=cor
            )

            if falhas:
                embed.add_field(name=loc.get("all_fail_title", "Falhas"), value="\n".join(falhas), inline=False)

            await self._responder(ctx, embed=embed)
            return

        # --- LÓGICA: RECARREGAR MÓDULO ESPECÍFICO ---
        cog_limpo = cog.replace("cog:", "").strip()
        if cog_limpo.startswith("cogs."):
            cog_limpo = cog_limpo[5:] 

        cog_path = f"cogs.{cog_limpo}"

        if cog_path == current_ext:
            embed = discord.Embed(description=loc.get("self_reload", "Não posso me recarregar!"), color=discord.Color.red())
            await self._responder(ctx, embed=embed)
            return

        # Tenta Reload
        try:
            await self.bot.reload_extension(cog_path)

            embed = discord.Embed(
                title=loc.get("reload_success_title", "Sucesso"),
                description=loc.get("reload_success_desc", "Módulo `{cog_path}` atualizado.").format(cog_path=cog_path),
                color=discord.Color.green()
            )

            await self._responder(ctx, embed=embed)
            logger.info(f"[RELOAD SUCESSO] '{cog_path}' recarregado.")
            return

        except commands.ExtensionNotLoaded:
            logger.info(f"[LOAD AUTOMÁTICO] '{cog_path}' não estava carregado. Tentando load...")
            pass 

        except Exception as e:
            await self._lidar_erro_extensao(ctx, cog_path, e, acao="atualizar")
            return

        # Tenta Load 
        try:
            await self.bot.load_extension(cog_path)

            embed = discord.Embed(
                title=loc.get("load_success_title", "Novo Módulo"),
                description=loc.get("load_success_desc", "Módulo `{cog_path}` carregado.").format(cog_path=cog_path),
                color=discord.Color.blue()
            )

            await self._responder(ctx, embed=embed)
            logger.info(f"[LOAD SUCESSO] Novo módulo '{cog_path}' ativado.")

        except Exception as e:
            await self._lidar_erro_extensao(ctx, cog_path, e, acao="carregar")

    async def _lidar_erro_extensao(self, ctx: commands.Context, cog_path: str, e: Exception, acao: str):
        """Helper para tratar erros usando Dot Notation e fallbacks .get()"""
        loc = self._get_loc()
        embed = discord.Embed(title=loc.get("err_title", "Erro ao {acao}").format(acao=acao), color=discord.Color.red())

        if isinstance(e, commands.ExtensionNotFound):
            embed.description = loc.get("err_not_found", "Arquivo para `{cog_path}` não encontrado.").format(cog_path=cog_path)

        elif isinstance(e, commands.NoEntryPointError):
            embed.description = loc.get("err_no_setup", "Falta a função setup em `{cog_path}`.").format(cog_path=cog_path)

        elif isinstance(e, commands.ExtensionFailed):
            erro_real = getattr(e, 'original', e)
            tb = self._formatar_traceback(erro_real)
            embed.description = loc.get("err_syntax", "Erro de sintaxe em `{cog_path}`.").format(cog_path=cog_path)
            embed.add_field(name="Traceback", value=f"```py\n{tb}\n```", inline=False)
            logger.error(f"[FALHA CRÍTICA] Erro ao {acao} '{cog_path}': {erro_real}", exc_info=True)

        else:
            tb = self._formatar_traceback(e)
            embed.description = loc.get("err_bizarre", "Erro inesperado ao {acao} `{cog_path}`.").format(acao=acao, cog_path=cog_path)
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
    # TRATAMENTO DE ERROS
    # ==========================================
    @reload.error
    async def reload_error(self, ctx: commands.Context, error: commands.CommandError):
        loc = self._get_loc()
        embed = discord.Embed(color=discord.Color.red())

        if isinstance(error, commands.NotOwner):
            logger.warning(f"[RELOAD NEGADO] Usuário não autorizado '{ctx.author.name}' tentou usar o comando.")
            embed.description = loc.get("err_not_owner", "Acesso Negado.")
        elif isinstance(error, commands.MissingRequiredArgument):
            embed.description = loc.get("err_missing_arg", "Faltou o argumento.")
        else:
            logger.error(f"[RELOAD ERRO DESCONHECIDO] {error}", exc_info=True)
            embed.title = "❌ Erro Interno"
            embed.description = loc.get("err_internal", "Ocorreu uma falha no sistema.")

        await self._responder(ctx, embed=embed)

async def setup(bot: commands.Bot):
    await bot.add_cog(Developer(bot))
