import discord
from discord.ext import commands

# Fallback caso o YAML não exista ou esteja incompleto
DEFAULT_MSGS = {
    "embed_title": "Central de Ajuda da Saka",
    "embed_description": "Todos os comandos que você pode usar neste servidor.",
    "embed_footer": "Página {current}/{total}",
    "category_slash": "Comandos Slash (/)",
    "category_prefix": "Comandos de Prefixo ({prefix})",
    "no_commands": "Você não tem permissão para usar nenhum comando.",
    "slash_format": "`/{name}` — {description}",
    "prefix_format": "`{prefix}{name}` — {description}",
    "page_indicator": "Página {current} de {total}",
    "timeout": "Este menu expirou. Use o comando novamente para abrir uma nova ajuda.",
}


class HelpView(discord.ui.View):
    """View com botões de navegação e timeout configurável."""

    def __init__(self, pages: list[discord.Embed], timeout: float = 120.0):
        super().__init__(timeout=timeout)
        self.pages = pages
        self.current_page = 0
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
        """Exibe a mensagem de timeout e desabilita os botões."""
        for item in self.children:
            item.disabled = True
        if self.message:
            # Substitui o embed pela mensagem de timeout definida no YAML
            timeout_text = getattr(self, "timeout_text", "Menu expirado.")
            embed = discord.Embed(
                title="⏳ Ajuda",
                description=timeout_text,
                color=discord.Color.orange(),
            )
            try:
                await self.message.edit(embed=embed, view=self)
            except discord.HTTPException:
                pass


class HelpCog(commands.Cog, name="Ajuda"):
    """Comando de ajuda híbrido (!help e /help) com paginação dinâmica."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def _get_prefix(self, ctx: commands.Context) -> str:
        """Obtém o prefixo real do bot para o servidor atual."""
        if ctx.interaction:
            # No slash, usamos o get_prefix interno (que pode ser um callable)
            if callable(self.bot.command_prefix):
                # Se for callable, precisamos de uma mensagem simulada; ctx.message já existe para híbridos
                prefixes = await self.bot.command_prefix(self.bot, ctx.message)
                return prefixes[0] if isinstance(prefixes, list) else prefixes
            return self.bot.command_prefix or "!"
        else:
            # No modo prefixo, ctx.prefix já é o correto
            return ctx.prefix

    async def _build_pages(self, ctx: commands.Context) -> list[discord.Embed]:
        """Monta as páginas do menu de ajuda com base no YAML e nos comandos do bot."""
        data = self.bot.config.get_locale("moderation.help", DEFAULT_MSGS)

        # Carrega todos os textos do locale
        embed_title = data["embed_title"]
        embed_description = data["embed_description"]
        embed_footer = data["embed_footer"]
        cat_slash_title = data["category_slash"]
        cat_prefix_title = data["category_prefix"]
        no_commands = data["no_commands"]
        slash_fmt = data["slash_format"]
        prefix_fmt = data["prefix_format"]
        timeout_text = data["timeout"]

        # Prefixo real (usa await porque pode ser callable)
        prefix = await self._get_prefix(ctx)
        # Formata o título da categoria de prefixo
        cat_prefix_title = cat_prefix_title.format(prefix=prefix)

        # Coleta todos os comandos que o usuário pode executar
        available_cmds = []
        for cmd in self.bot.commands:
            if cmd.hidden:  # ignora comandos ocultos
                continue
            try:
                if await cmd.can_run(ctx):
                    available_cmds.append(cmd)
            except commands.CommandError:
                pass

        # Se não há comandos disponíveis, retorna uma página única com a mensagem "no_commands"
        if not available_cmds:
            embed = discord.Embed(
                title=embed_title,
                description=no_commands,
                color=discord.Color.red(),
            )
            embed.set_footer(text=embed_footer.format(current=1, total=1))
            return [embed], timeout_text

        # Gera as linhas formatadas para cada categoria
        slash_lines = []
        prefix_lines = []

        for cmd in available_cmds:
            # Nome qualificado (ex: "grupo subcomando")
            qualified = cmd.qualified_name
            desc = cmd.short_doc or cmd.description or "Sem descrição."

            # Comandos que aceitam slash: todos os híbridos (ou slash puros)
            if hasattr(cmd, "to_slash") or getattr(cmd, "slash_command", False):
                slash_lines.append(slash_fmt.format(name=qualified, description=desc))

            # Comandos de prefixo: qualquer comando (todos podem ser invocados por prefixo)
            prefix_lines.append(
                prefix_fmt.format(prefix=prefix, name=qualified, description=desc)
            )

        # Função auxiliar para criar páginas a partir de uma lista de linhas
        def make_category_pages(title: str, lines: list[str]) -> list[discord.Embed]:
            pages = []
            current_desc = ""
            for line in lines:
                # Se a linha sozinha estourar o limite, divida de forma bruta (caso extremo)
                if len(line) > 4096:
                    continue
                if len(current_desc) + len(line) + 1 > 4096:
                    embed = discord.Embed(
                        title=title,
                        description=current_desc.strip(),
                        color=discord.Color.blurple(),
                    )
                    pages.append(embed)
                    current_desc = line + "\n"
                else:
                    current_desc += line + "\n"
            # Última página da categoria
            if current_desc:
                embed = discord.Embed(
                    title=title,
                    description=current_desc.strip(),
                    color=discord.Color.blurple(),
                )
                pages.append(embed)
            return pages

        # Cria páginas para cada categoria (somente se houver conteúdo)
        slash_pages = make_category_pages(cat_slash_title, slash_lines)
        prefix_pages = make_category_pages(cat_prefix_title, prefix_lines)

        # Página introdutória (opcional, mas útil)
        intro = discord.Embed(
            title=embed_title,
            description=embed_description,
            color=discord.Color.blurple(),
        )

        # Junta tudo: intro + páginas slash + páginas prefix
        all_pages = [intro] + slash_pages + prefix_pages

        # Adiciona rodapé com numeração em cada página
        total = len(all_pages)
        for i, page in enumerate(all_pages):
            page.set_footer(text=embed_footer.format(current=i + 1, total=total))

        return all_pages, timeout_text

    @commands.hybrid_command(name="help", description="Abre o menu de ajuda da Saka")
    async def help_command(self, ctx: commands.Context):
        """Comando híbrido (!help ou /help)."""
        pages, timeout_text = await self._build_pages(ctx)
        view = HelpView(pages, timeout=120.0)
        view.timeout_text = timeout_text  # guarda para usar no on_timeout

        # Envia de acordo com o tipo de invocação
        if ctx.interaction:  # Slash → efêmero
            await ctx.send(embed=pages[0], view=view, ephemeral=True)
        else:  # Prefixo → mensagem normal com delete_after
            message = await ctx.send(embed=pages[0], view=view, delete_after=120.0)
            view.message = message  # permite edição no timeout


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))