import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.help')

# =====================================================================
#   MENSAGENS PADRÃO (GENÉRICAS E FUNCIONAIS)
# =====================================================================
DEFAULT_MSGS = {
    "embed_title": "Central de Ajuda",
    "embed_description": "Aqui estão os comandos que você pode usar neste servidor.",
    "embed_footer": "Página {current}/{total} • Use os botões para navegar",
    "category_slash": "Comandos Slash (/)",
    "category_prefix": "Comandos de Prefixo ({prefix})",
    "no_commands": "Nenhum comando disponível nesta categoria.",
    "slash_format": "`/{name}` — {description}",
    "prefix_format": "`{prefix}{name}` — {description}",
    "page_indicator": "Página {current} de {total}",
    "timeout": "Menu de ajuda expirado. Use o comando novamente.",
    "error_generic": "Erro ao exibir a ajuda.",
    "no_dm": "Este comando não pode ser usado em DMs.",
}
# =====================================================================

CMDS_PER_PAGE = 8


class HelpPaginator(discord.ui.View):
    """View com botões de navegação para o menu de ajuda paginado."""

    def __init__(self, pages: list[discord.Embed], msgs: dict, *, timeout: float = 120.0) -> None:
        super().__init__(timeout=timeout)
        self.pages = pages
        self.msgs = msgs
        self.current_page = 0
        self.total_pages = len(pages)
        self._update_buttons()

    def _update_buttons(self) -> None:
        children = list(self.children)
        children[0].disabled = self.current_page == 0
        children[1].disabled = self.current_page == 0
        children[2].disabled = self.current_page >= self.total_pages - 1
        children[3].disabled = self.current_page >= self.total_pages - 1

    def _build_embed(self) -> discord.Embed:
        embed = self.pages[self.current_page]
        footer_text = self.msgs["embed_footer"].format(
            current=self.current_page + 1, total=self.total_pages
        )
        embed.set_footer(text=footer_text)
        return embed

    async def _go_to_page(self, interaction: discord.Interaction, page: int) -> None:
        if 0 <= page < self.total_pages:
            self.current_page = page
            self._update_buttons()
            embed = self._build_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="⏮️", style=discord.ButtonStyle.secondary, row=1)
    async def btn_first(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._go_to_page(interaction, 0)

    @discord.ui.button(label="◀️", style=discord.ButtonStyle.primary, row=1)
    async def btn_prev(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._go_to_page(interaction, self.current_page - 1)

    @discord.ui.button(label="▶️", style=discord.ButtonStyle.primary, row=1)
    async def btn_next(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._go_to_page(interaction, self.current_page + 1)

    @discord.ui.button(label="⏭️", style=discord.ButtonStyle.secondary, row=1)
    async def btn_last(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        await self._go_to_page(interaction, self.total_pages - 1)

    async def on_timeout(self) -> None:
        for child in self.children:
            child.disabled = True
        if self.pages:
            embed = self.pages[self.current_page]
            embed.set_footer(text=self.msgs["timeout"])
        try:
            await self.message.edit(embed=embed, view=self)
        except (discord.NotFound, discord.HTTPException):
            pass


class HelpCog(commands.Cog):
    """Sistema de ajuda híbrido com paginação e filtro por permissões."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="help", description="Exibe a ajuda dos comandos que você pode usar.")
    @app_commands.guild_only()
    async def help_slash(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)

        msgs = self._get_msgs()
        pages = self._build_pages(interaction, msgs)

        if not pages:
            embed = discord.Embed(
                title=msgs["embed_title"],
                description=msgs["no_commands"],
                color=discord.Color.blue(),
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        view = HelpPaginator(pages, msgs)
        embed = view._build_embed()
        await interaction.followup.send(embed=embed, view=view, ephemeral=True)
        view.message = await interaction.original_response()

        logger.info(f"Ajuda slash exibida para {interaction.user.name}")

    @commands.command(name="help", aliases=["ajuda", "comandos"])
    @commands.guild_only()
    async def help_prefix(self, ctx: commands.Context) -> None:
        msgs = self._get_msgs()
        pages = self._build_pages(ctx, msgs)

        if not pages:
            embed = discord.Embed(
                title=msgs["embed_title"],
                description=msgs["no_commands"],
                color=discord.Color.blue(),
            )
            await ctx.send(embed=embed, delete_after=120)
            return

        view = HelpPaginator(pages, msgs)
        embed = view._build_embed()
        message = await ctx.send(embed=embed, view=view)
        view.message = message

        logger.info(f"Ajuda prefixo exibida para {ctx.author.name}")

    def _build_pages(
        self, source: discord.Interaction | commands.Context, msgs: dict
    ) -> list[discord.Embed]:
        prefix_cmds = self._get_visible_prefix_commands(source)
        slash_cmds = self._get_visible_slash_commands(source)

        all_entries = []
        prefix_str = self._resolve_prefix(source)

        for cmd in prefix_cmds:
            desc = cmd.short_doc or cmd.help or "Sem descrição."
            formatted = msgs["prefix_format"].format(prefix=prefix_str, name=cmd.name, description=desc)
            all_entries.append((msgs["category_prefix"].format(prefix=prefix_str), formatted))

        for cmd in slash_cmds:
            full_name = cmd.qualified_name if hasattr(cmd, 'qualified_name') else cmd.name
            desc = cmd.description or "Sem descrição."
            formatted = msgs["slash_format"].format(name=full_name, description=desc)
            all_entries.append((msgs["category_slash"], formatted))

        if not all_entries:
            return []

        categories: dict[str, list[str]] = {}
        for cat, entry in all_entries:
            categories.setdefault(cat, []).append(entry)

        pages = []
        current_page = None
        current_count = 0

        for cat_name, entries in categories.items():
            if current_page is None or current_count + 1 + len(entries) > CMDS_PER_PAGE:
                current_page = self._new_page(msgs)
                pages.append(current_page)
                current_count = 0
            field_value = "\n".join(entries)
            current_page.add_field(name=cat_name, value=field_value, inline=False)
            current_count += 1 + len(entries)

        return pages

    def _new_page(self, msgs: dict) -> discord.Embed:
        return discord.Embed(
            title=msgs["embed_title"],
            description=msgs["embed_description"],
            color=discord.Color.blue(),
        )

    def _get_visible_prefix_commands(
        self, source: discord.Interaction | commands.Context
    ) -> list[commands.Command]:
        visible = []
        for cmd in self.bot.commands:
            if cmd.hidden or cmd.name in ("help", "jishaku"):
                continue
            if isinstance(source, commands.Context) and not self._user_can_use_prefix(cmd, source):
                continue
            visible.append(cmd)
        return sorted(visible, key=lambda c: c.name)

    def _get_visible_slash_commands(
        self, source: discord.Interaction | commands.Context
    ) -> list[app_commands.Command]:
        all_flat = self._flatten_slash_commands(self.bot.tree.get_commands())
        visible = []
        for cmd in all_flat:
            if cmd.name.startswith("_"):
                continue
            if isinstance(source, discord.Interaction) and not self._user_can_use_slash(cmd, source):
                continue
            visible.append(cmd)
        return sorted(visible, key=lambda c: c.qualified_name if hasattr(c, 'qualified_name') else c.name)

    def _flatten_slash_commands(
        self, commands_list: list[app_commands.Command | app_commands.Group]
    ) -> list[app_commands.Command]:
        result = []
        for cmd in commands_list:
            if isinstance(cmd, app_commands.Group):
                for sub in cmd.commands:
                    result.append(sub)
            else:
                result.append(cmd)
        return result

    # =====================================================================
    #   FILTROS DE PERMISSÃO (CORRIGIDOS)
    # =====================================================================
    def _user_can_use_slash(
        self, cmd: app_commands.Command, interaction: discord.Interaction
    ) -> bool:
        member = interaction.user

        if cmd._attr_default_permissions is not None:
            perms = cmd._attr_default_permissions
            member_perms = interaction.channel.permissions_for(member)
            if not member_perms.is_superset(perms):
                return False

        for check in cmd.checks:
            try:
                result = check(interaction)
                if result is False:
                    return False
            except app_commands.CheckFailure:
                return False
            except Exception:
                return False

        return True

    def _user_can_use_prefix(
        self, cmd: commands.Command, ctx: commands.Context
    ) -> bool:
        if not cmd.checks:
            return True
        for check in cmd.checks:
            try:
                if not check(ctx):
                    return False
            except Exception:
                return False
        return True

    def _resolve_prefix(self, source: discord.Interaction | commands.Context) -> str:
        guild = source.guild if source.guild else None
        if guild:
            prefixo = self.bot.config.get(f"prefixos.{guild.id}", None)
            if prefixo:
                return prefixo
        return "!"

    def _get_msgs(self) -> dict:
        # Caminho ajustado para sua estrutura: config/locales/pt_br/help.yml
        return self.bot.config.get_locale("moderation.help", DEFAULT_MSGS)

    @help_slash.error
    async def help_slash_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        msgs = self._get_msgs()
        if isinstance(error, app_commands.NoPrivateMessage):
            msg = msgs["no_dm"]
        else:
            logger.error(f"Erro no /help: {error}", exc_info=True)
            msg = msgs["error_generic"]

        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

    @help_prefix.error
    async def help_prefix_error(
        self, ctx: commands.Context, error: commands.CommandError
    ) -> None:
        msgs = self._get_msgs()
        if isinstance(error, commands.NoPrivateMessage):
            msg = msgs["no_dm"]
        else:
            logger.error(f"Erro no !help: {error}", exc_info=True)
            msg = msgs["error_generic"]
        await ctx.send(msg, delete_after=15)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(HelpCog(bot))