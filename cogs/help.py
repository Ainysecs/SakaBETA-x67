import discord
from discord import app_commands
from discord.ext import commands

# Fallback mínimo caso o YAML não exista
DEFAULT_MSGS = {
    "embed_title": "Central de Ajuda da Saka",
    "embed_description": "Todos os comandos que você pode usar neste servidor.",
    "embed_footer": "Página {current}/{total}",
    "category_slash": "Comandos Slash (/)",
    "no_commands": "Você não tem permissão para usar nenhum comando.",
    "slash_format": "`/{name}` — {description}",
    "timeout": "Este menu expirou. Use /help novamente.",
}


class HelpView(discord.ui.View):
    """View com botões de navegação."""

    def __init__(self, pages: list[discord.Embed], timeout_text: str, timeout: float = 120.0):
        super().__init__(timeout=timeout)
        self.pages = pages
        self.current_page = 0
        self.timeout_text = timeout_text
        self._update_buttons()

    def _update_buttons(self):
        self.first_page.disabled = self.current_page == 0
        self.prev_page.disabled = self.current_page == 0
        self.next_page.disabled = self.current_page == len(self.pages) - 1
        self.last_page.disabled = self.current_page == len(self.pages) - 1

    async def _update_message(self, interaction: discord.Interaction):
        self._update_buttons()
        await interaction.response.edit_message(
            embed=self.pages[self.current_page], view=self
        )

    @discord.ui.button(emoji="⏮️", style=discord.ButtonStyle.secondary)
    async def first_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = 0
        await self._update_message(interaction)

    @discord.ui.button(emoji="◀️", style=discord.ButtonStyle.secondary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page -= 1
        await self._update_message(interaction)

    @discord.ui.button(emoji="▶️", style=discord.ButtonStyle.secondary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page += 1
        await self._update_message(interaction)

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary)
    async def last_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page = len(self.pages) - 1
        await self._update_message(interaction)

    async def on_timeout(self):
        for item in self.children:
            item.disabled = True
        if self.message:
            embed = discord.Embed(
                title="⏳ Ajuda",
                description=self.timeout_text,
                color=discord.Color.orange(),
            )
            try:
                await self.message.edit(embed=embed, view=self)
            except discord.HTTPException:
                pass


class HelpCog(commands.Cog, name="Ajuda"):
    """Comando /help com paginação automática – somente slash."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _build_pages(self, interaction: discord.Interaction) -> tuple[list[discord.Embed], str]:
        """Constrói as páginas de ajuda com base nos comandos slash disponíveis."""
        data = self.bot.config.get_locale("moderation.help", DEFAULT_MSGS)

        embed_title = data["embed_title"]
        embed_description = data["embed_description"]
        embed_footer = data["embed_footer"]
        cat_slash_title = data["category_slash"]
        no_commands = data["no_commands"]
        slash_fmt = data["slash_format"]
        timeout_text = data["timeout"]

        # Obtém um contexto "falso" para verificar permissões (usando o canal e autor da interação)
        ctx = await self.bot.get_context(interaction)
        available_cmds = []
        for cmd in self.bot.commands:
            if cmd.hidden:
                continue
            try:
                if await cmd.can_run(ctx):
                    available_cmds.append(cmd)
            except commands.CommandError:
                pass

        if not available_cmds:
            embed = discord.Embed(
                title=embed_title,
                description=no_commands,
                color=discord.Color.red(),
            )
            embed.set_footer(text=embed_footer.format(current=1, total=1))
            return [embed], timeout_text

        # Somente comandos que podem ser invocados via slash (híbridos ou app_commands)
        slash_lines = []
        for cmd in available_cmds:
            # Um comando é "slasheável" se for híbrido ou app_commands.Command
            if hasattr(cmd, 'to_slash') or isinstance(cmd, app_commands.Command):
                qualified = cmd.qualified_name
                desc = cmd.short_doc or cmd.description or "Sem descrição."
                slash_lines.append(slash_fmt.format(name=qualified, description=desc))

        if not slash_lines:
            embed = discord.Embed(
                title=embed_title,
                description=no_commands,
                color=discord.Color.red(),
            )
            embed.set_footer(text=embed_footer.format(current=1, total=1))
            return [embed], timeout_text

        # Divide as linhas em páginas
        pages = []
        current_desc = ""
        for line in slash_lines:
            if len(line) > 4096:  # proteção extrema
                continue
            if len(current_desc) + len(line) + 1 > 4096:
                embed = discord.Embed(
                    title=cat_slash_title,
                    description=current_desc.strip(),
                    color=discord.Color.blurple(),
                )
                pages.append(embed)
                current_desc = line + "\n"
            else:
                current_desc += line + "\n"
        if current_desc:
            embed = discord.Embed(
                title=cat_slash_title,
                description=current_desc.strip(),
                color=discord.Color.blurple(),
            )
            pages.append(embed)

        # Página introdutória no início
        intro = discord.Embed(
            title=embed_title,
            description=embed_description,
            color=discord.Color.blurple(),
        )
        all_pages = [intro] + pages

        # Numeração no rodapé
        total = len(all_pages)
        for i, page in enumerate(all_pages):
            page.set_footer(text=embed_footer.format(current=i + 1, total=total))

        return all_pages, timeout_text

    @app_commands.command(name="help", description="Mostra o menu de ajuda com todos os comandos disponíveis.")
    async def help_command(self, interaction: discord.Interaction):
        """Comando slash /help."""
        pages, timeout_text = await self._build_pages(interaction)
        view = HelpView(pages, timeout_text, timeout=120.0)

        # Envia efêmero
        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)
        # Guarda a mensagem original para editar no timeout (opcional)
        view.message = await interaction.original_response()


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))