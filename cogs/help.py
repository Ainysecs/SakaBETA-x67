import discord
from discord.ext import commands

# Fallback mínimo caso o YAML não exista ou esteja vazio
DEFAULT_MSGS = {
    "title": "Central de Ajuda",
    "description": "Use os botões abaixo para navegar entre as categorias.",
    "categories": [
        {
            "name": "🌐 Geral",
            "description": "Comandos básicos do bot.",
            "commands": [
                {"name": "!help", "description": "Exibe este menu de ajuda."}
            ]
        }
    ]
}


class HelpView(discord.ui.View):
    """View com botões de navegação que se adapta ao número de páginas."""

    def __init__(self, pages: list[discord.Embed], timeout: float = 120.0):
        super().__init__(timeout=timeout)
        self.pages = pages
        self.current_page = 0
        self._update_buttons()

    def _update_buttons(self):
        """Habilita/desabilita os botões conforme a página atual."""
        # Primeiro botão: ir para primeira página
        self.first_page.disabled = self.current_page == 0
        # Botão anterior
        self.prev_page.disabled = self.current_page == 0
        # Próximo botão
        self.next_page.disabled = self.current_page == len(self.pages) - 1
        # Último botão
        self.last_page.disabled = self.current_page == len(self.pages) - 1

    async def _update_message(self, interaction: discord.Interaction):
        """Atualiza a mensagem com a nova página e os botões."""
        self._update_buttons()
        await interaction.response.edit_message(
            embed=self.pages[self.current_page], view=self
        )

    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary, row=0)
    async def first_page(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.current_page = 0
        await self._update_message(interaction)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary, row=0)
    async def prev_page(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.current_page -= 1
        await self._update_message(interaction)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary, row=0)
    async def next_page(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.current_page += 1
        await self._update_message(interaction)

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary, row=0)
    async def last_page(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.current_page = len(self.pages) - 1
        await self._update_message(interaction)

    async def on_timeout(self):
        """Desabilita todos os botões quando o tempo limite é atingido."""
        for item in self.children:
            item.disabled = True
        # Tenta editar a mensagem se ainda existir
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class HelpCog(commands.Cog, name="Ajuda"):
    """Comando de ajuda híbrido com menu paginado."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _build_pages(self) -> list[discord.Embed]:
        """
        Constrói a lista de embeds a partir do arquivo YAML de locale.
        Cada categoria vira uma página.
        """
        data = self.bot.config.get_locale("moderation.help", DEFAULT_MSGS)
        pages = []
        categories = data.get("categories", [])

        # Se não houver categorias, tenta usar uma lista plana de comandos
        if not categories and "commands" in data:
            embed = discord.Embed(
                title=data.get("title", "Ajuda"),
                description=data.get("description", ""),
                color=discord.Color.blurple(),
            )
            for cmd in data["commands"]:
                embed.add_field(
                    name=cmd.get("name", "?"),
                    value=cmd.get("description", "Sem descrição."),
                    inline=False,
                )
            pages.append(embed)
            return pages

        # Monta uma página por categoria
        for category in categories:
            embed = discord.Embed(
                title=category.get("name", "Categoria"),
                description=category.get("description", ""),
                color=discord.Color.blurple(),
            )
            for cmd in category.get("commands", []):
                embed.add_field(
                    name=cmd.get("name", "?"),
                    value=cmd.get("description", "Sem descrição."),
                    inline=False,
                )
            pages.append(embed)

        # Fallback final: se ainda estiver vazio
        if not pages:
            embed = discord.Embed(
                title="Ajuda",
                description="Nenhum comando disponível no momento.",
                color=discord.Color.orange(),
            )
            pages.append(embed)

        return pages

    @commands.hybrid_command(name="help", description="Abre o menu de ajuda do bot")
    async def help_command(self, ctx: commands.Context):
        """Comando híbrido (!help ou /help)."""
        pages = self._build_pages()
        view = HelpView(pages, timeout=120.0)

        # Diferencia o comportamento entre slash e prefixo
        if ctx.interaction:  # Comando slash -> mensagem efêmera
            await ctx.send(embed=pages[0], view=view, ephemeral=True)
        else:  # Comando prefixo -> mensagem normal que se apaga em 120s
            message = await ctx.send(embed=pages[0], view=view, delete_after=120)
            # Guarda a mensagem na view para conseguir editar no timeout
            view.message = message


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))