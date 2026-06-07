import logging
import traceback

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger(__name__)

class HelpDropdown(discord.ui.Select):
    """Menu suspenso interativo para seleção de categorias de ajuda."""
    
    def __init__(self, config_help: dict, bot_user: discord.ClientUser):
        self.config_help = config_help
        self.categorias = config_help.get("categorias", {})
        self.bot_user = bot_user

        options = []
        for key, dados in self.categorias.items():
            nome_bruto = dados.get("nome", key)
            
            # Extração segura de emoji (prioriza o campo 'emoji' na configuração)
            emoji = dados.get("emoji")
            label = nome_bruto
            
            # Fallback seguro: se não tiver o campo 'emoji', mas tiver um ícone no texto
            if not emoji and " " in nome_bruto:
                primeira_parte = nome_bruto.split()[0]
                # Verifica se a primeira parte não é texto alfanumérico comum
                if not primeira_parte.isalnum():  
                    emoji = primeira_parte
                    label = nome_bruto.replace(emoji, "").strip()
            
            # Proteção contra limites do Discord (máximo 100 caracteres)
            label = label[:100]

            options.append(discord.SelectOption(
                label=label, 
                value=key,
                emoji=emoji, 
                description=dados.get("descricao", f"Ver comandos de {label}")[:100]
            ))

        super().__init__(
            placeholder=self.config_help.get("messages", {}).get("placeholder", "Selecione uma categoria de comandos..."),
            min_values=1,
            max_values=1,
            options=options[:25]
        )

    async def callback(self, interaction: discord.Interaction):
        categoria_key = self.values[0]
        dados_cat = self.categorias.get(categoria_key, {})
        msgs = self.config_help.get("messages", {})

        embed = discord.Embed(
            title=dados_cat.get("nome", "Categoria Desconhecida"),
            description=f"{dados_cat.get('descricao', '')}\n\n{msgs.get('hybrid_note', '')}",
            color=discord.Color.blurple()
        )

        comandos_lista = dados_cat.get("comandos", [])
        if comandos_lista:
            linhas = [f"**{item.get('cmd', '?')}** - {item.get('desc', 'Sem descrição')}" for item in comandos_lista]
            embed.add_field(name="Comandos Disponíveis", value="\n".join(linhas), inline=False)
        else:
            embed.add_field(name="Comandos Disponíveis", value="Nenhum comando encontrado aqui.", inline=False)

        icone_bot = self.bot_user.display_avatar.url if self.bot_user.display_avatar else None
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icone_bot)

        await interaction.response.edit_message(embed=embed)


class HelpView(discord.ui.View):
    """View que gerencia o tempo de vida do Dropdown do comando /help."""
    
    def __init__(self, config_help: dict, bot_user: discord.ClientUser):
        super().__init__(timeout=120)
        self.dropdown = HelpDropdown(config_help, bot_user)
        self.add_item(self.dropdown)
        self.message: discord.Message | None = None

    async def on_timeout(self):
        """Desativa o dropdown visualmente quando o tempo expira."""
        self.dropdown.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    async def on_error(self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item):
        logger.error(f"Erro no Dropdown de Ajuda: {error}\n{traceback.format_exc()}")
        if not interaction.response.is_done():
            await interaction.response.send_message("❌ Ocorreu um erro interno ao carregar esta categoria.", ephemeral=True)


class HelpCog(commands.Cog):
    """Módulo unificado de Ajuda da Saka."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Remoção segura do comando help nativo
        if self.bot.get_command("help"):
            self.bot.remove_command("help")

    def _get_help_config(self) -> dict:
        """Busca dinamicamente a configuração de ajuda com base no idioma atual."""
        if not hasattr(self.bot, 'config'):
            return {}
        
        # Pega o idioma global do CoreGear (padrão pt_br)
        idioma = self.bot.config.get("saka.idioma_base", "pt_br")
        # Normaliza caso você cadastre "pt-BR" em algum lugar, garantindo a chave "pt_br"
        idioma_normalizado = idioma.replace("-", "_").lower()
        
        # Faz a busca dinâmica (ex: locales.pt_br.help)
        return self.bot.config.get(f"locales.{idioma_normalizado}.help", {})

    def _gerar_embed_categoria(self, config_help: dict, categoria_key: str) -> discord.Embed:
        """Gera o embed direto para uma categoria específica."""
        dados_cat = config_help.get("categorias", {}).get(categoria_key, {})
        msgs = config_help.get("messages", {})

        embed = discord.Embed(
            title=dados_cat.get("nome", "Categoria"),
            description=f"{dados_cat.get('descricao', '')}\n\n{msgs.get('hybrid_note', '')}",
            color=discord.Color.blurple()
        )

        comandos_lista = dados_cat.get("comandos", [])
        if comandos_lista:
            linhas = [f"**{item.get('cmd', '?')}** - {item.get('desc', 'Sem descrição')}" for item in comandos_lista]
            embed.add_field(name="Comandos Disponíveis", value="\n".join(linhas), inline=False)

        icone_bot = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icone_bot)
        return embed

    # ==========================================
    # AUTOCOMPLETE DINÂMICO
    # ==========================================
    async def categoria_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        config_help = self._get_help_config()
        categorias = config_help.get("categorias", {})

        choices = []
        for key, dados in categorias.items():
            nome = dados.get("nome", key)
            if current.lower() in nome.lower() or current.lower() in key.lower():
                
                # Limpeza elegante para o Autocomplete não ficar poluído com emojis se não houver espaço
                label_limpo = nome
                if not dados.get("emoji") and " " in nome and not nome.split()[0].isalnum():
                    label_limpo = nome.replace(nome.split()[0], "").strip()
                
                choices.append(app_commands.Choice(name=label_limpo[:100], value=key))

        return choices[:25]

    # ==========================================
    # COMANDO HÍBRIDO PRINCIPAL
    # ==========================================
    @commands.hybrid_command(name="help", description="Mostra o painel interativo de comandos da Saka.", aliases=["ajuda"])
    @app_commands.describe(categoria="Deseja ir direto para uma categoria específica?")
    @app_commands.autocomplete(categoria=categoria_autocomplete)
    async def help_command(self, ctx: commands.Context, categoria: str | None = None):
        
        config_help = self._get_help_config()
        if not config_help:
            await ctx.send("❌ As configurações de ajuda não foram encontradas no sistema.", ephemeral=True)
            return

        msgs = config_help.get("messages", {})

        # Fluxo 1: Usuário pediu uma categoria específica direto via Autocomplete
        if categoria:
            categoria_key = categoria.lower()
            if categoria_key in config_help.get("categorias", {}):
                embed = self._gerar_embed_categoria(config_help, categoria_key)

                if ctx.interaction:
                    await ctx.send(embed=embed, ephemeral=True)
                else:
                    msg = await ctx.send(embed=embed, delete_after=120)
                    try: 
                        await ctx.message.delete()
                    except discord.Forbidden: 
                        pass
                return
            else:
                erro_msg = msgs.get("invalid_category", "❌ Categoria '{cat}' inválida.").replace("{cat}", categoria)
                await ctx.send(erro_msg, ephemeral=True, delete_after=10)
                return

        # Fluxo 2: Menu interativo padrão
        embed_inicial = discord.Embed(
            title=msgs.get("main_title", "Central de Ajuda"),
            description=msgs.get("main_description", "Selecione uma categoria abaixo."),
            color=discord.Color.blurple()
        )
        icone_bot = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
        if icone_bot:
            embed_inicial.set_thumbnail(url=icone_bot)

        view = HelpView(config_help, self.bot.user)

        if ctx.interaction:
            await ctx.send(embed=embed_inicial, view=view, ephemeral=True)
            try:
                view.message = await ctx.interaction.original_response()
            except discord.HTTPException:
                pass 
        else:
            msg = await ctx.send(embed=embed_inicial, view=view, delete_after=120)
            view.message = msg
            try:
                await ctx.message.delete()
            except discord.Forbidden:
                pass

async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))