import discord
from discord import app_commands
from discord.ext import commands
import logging
import traceback

logger = logging.getLogger(__name__)

DEFAULT_HELP_LOCALE = {
    "categorias": {},
    "messages": {
        "main_title": "Central de Ajuda",
        "main_description": "Use o menu abaixo para navegar pelos comandos.",
        "footer": "Sistema de Ajuda",
        "invalid_category": "Categoria '{cat}' não encontrada.",
        "dropdown_placeholder": "Selecione uma categoria...",
        "no_commands": "Nenhum comando nesta categoria.",
        "category_not_found": "Categoria Desconhecida"
    }
}

class HelpDropdown(discord.ui.Select):
    def __init__(self, locale: dict, bot_user: discord.ClientUser):
        self.locale = locale
        self.categorias = locale.get("categorias", {})
        self.bot_user = bot_user
        msgs = locale.get("messages", {})

        options = []
        for key, dados in self.categorias.items():
            nome_completo = dados.get("nome", key)
            parts = nome_completo.split(maxsplit=1)
            emoji = parts[0] if len(parts) > 1 and not parts[0].isascii() else None
            label = parts[1] if emoji and len(parts) > 1 else nome_completo
            label = label[:100]

            options.append(
                discord.SelectOption(
                    label=label,
                    value=key,
                    emoji=emoji,
                    description=f"Ver comandos de {label}"[:100],
                )
            )

        placeholder = msgs.get("dropdown_placeholder", "Selecione uma categoria...")[:100]
        super().__init__(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
            options=options[:25],
        )

    async def callback(self, interaction: discord.Interaction):
        categoria_key = self.values[0]
        dados_cat = self.categorias.get(categoria_key, {})
        msgs = self.locale.get("messages", {})

        embed = discord.Embed(
            title=dados_cat.get("nome", msgs.get("category_not_found", "Categoria Desconhecida")),
            description=dados_cat.get("descricao", ""),
            color=discord.Color.blurple(),
        )

        comandos_lista = dados_cat.get("comandos", [])
        if comandos_lista:
            linhas = [
                f"**{item.get('cmd', '?')}** - {item.get('desc', 'Sem descrição')}"
                for item in comandos_lista
            ]
            embed.add_field(name="Comandos", value="\n".join(linhas), inline=False)
        else:
            embed.add_field(
                name="Comandos",
                value=msgs.get("no_commands", "Nenhum comando."),
                inline=False,
            )

        icon_url = self.bot_user.display_avatar.url if self.bot_user.display_avatar else None
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icon_url)

        await interaction.response.edit_message(embed=embed)

class HelpView(discord.ui.View):
    def __init__(self, locale: dict, bot_user: discord.ClientUser):
        super().__init__(timeout=120)
        self.dropdown = HelpDropdown(locale, bot_user)
        self.add_item(self.dropdown)
        self.message: discord.Message | None = None

    async def on_timeout(self):
        self.dropdown.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item
    ):
        logger.error(f"Erro no Dropdown de Ajuda: {error}\n{traceback.format_exc()}")
        if not interaction.response.is_done():
            await interaction.response.send_message(
                "Ocorreu um erro ao carregar esta categoria.", ephemeral=True
            )

class HelpCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_locale(self) -> dict:
        """Obtém o dicionário de locale para o comando de ajuda."""
        return self.bot.config.get_locale("help", default=DEFAULT_HELP_LOCALE)

    async def categoria_autocomplete(
        self, interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        locale = self._get_locale()
        categorias = locale.get("categorias", {})

        choices = []
        for key, dados in categorias.items():
            nome = dados.get("nome", key)
            if current.lower() in nome.lower() or current.lower() in key.lower():
                label = nome.split(maxsplit=1)[-1] if " " in nome else nome
                choices.append(app_commands.Choice(name=label[:100], value=key))
        return choices[:25]

    @app_commands.command(
        name="help",
        description="Mostra o painel interativo de comandos do bot.",
    )
    @app_commands.describe(categoria="Vá direto para uma categoria específica.")
    @app_commands.autocomplete(categoria=categoria_autocomplete)
    async def help_command(
        self, interaction: discord.Interaction, categoria: str | None = None
    ):
        locale = self._get_locale()
        msgs = locale.get("messages", {})

        if categoria:
            dados_cat = locale.get("categorias", {}).get(categoria)
            if not dados_cat:
                erro = msgs.get("invalid_category", "Categoria '{cat}' inválida.").replace(
                    "{cat}", categoria
                )
                await interaction.response.send_message(erro, ephemeral=True)
                return

            embed = discord.Embed(
                title=dados_cat.get("nome", categoria),
                description=dados_cat.get("descricao", ""),
                color=discord.Color.blurple(),
            )
            comandos = dados_cat.get("comandos", [])
            if comandos:
                linhas = [
                    f"**{item.get('cmd', '?')}** - {item.get('desc', 'Sem descrição')}"
                    for item in comandos
                ]
                embed.add_field(name="Comandos", value="\n".join(linhas), inline=False)
            icon_url = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
            embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icon_url)
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        embed_inicial = discord.Embed(
            title=msgs.get("main_title", "Central de Ajuda"),
            description=msgs.get("main_description", "Selecione uma categoria abaixo."),
            color=discord.Color.blurple(),
        )
        icon_url = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
        embed_inicial.set_thumbnail(url=icon_url)

        view = HelpView(locale, self.bot.user)
        await interaction.response.send_message(embed=embed_inicial, view=view, ephemeral=True)
        view.message = await interaction.original_response()


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))
