import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.help')

# =====================================================================
#   MENSAGENS PADRÃO (GENÉRICAS E FUNCIONAIS)
#   A personalidade da Saka vai nos arquivos YAML em config/locales/
# =====================================================================
DEFAULT_MSGS = {
    # Títulos e descrições
    "embed_title": "Central de Ajuda",
    "embed_description": "Aqui estão os comandos que você pode usar neste servidor.",
    "embed_footer": "Página {current}/{total} • Use os botões para navegar",
    
    # Categorias
    "category_slash": "Comandos Slash (/)",
    "category_prefix": "Comandos de Prefixo ({prefix})",
    "no_commands": "Nenhum comando disponível nesta categoria.",
    
    # Formatos de linha
    "slash_format": "`/{name}` — {description}",
    "prefix_format": "`{prefix}{name}` — {description}",
    
    # Botões
    "btn_first": "⏮️ Primeiro",
    "btn_prev": "◀️ Anterior",
    "btn_next": "Próximo ▶️",
    "btn_last": "Último ⏭️",
    
    # Estados
    "page_indicator": "Página {current} de {total}",
    "timeout": "Menu de ajuda expirado. Use o comando novamente.",
    
    # Erros
    "error_generic": "Erro ao exibir a ajuda.",
    "no_dm": "Este comando não pode ser usado em DMs.",
}
# =====================================================================

# Comandos por página
CMDS_PER_PAGE = 8


class HelpPaginator(discord.ui.View):
    """View com botões de navegação para o menu de ajuda paginado."""

    def __init__(
        self,
        pages: list[discord.Embed],
        msgs: dict,
        *,
        timeout: float = 120.0,
    ) -> None:
        super().__init__(timeout=timeout)
        self.pages = pages
        self.msgs = msgs
        self.current_page = 0
        self.total_pages = len(pages)
        self._update_buttons()

    def _update_buttons(self) -> None:
        """Atualiza o estado dos botões conforme a página atual."""
        # Obtém os filhos na ordem: first, prev, indicator, next, last
        children = list(self.children)
        # first (índice 0)
        children[0].disabled = self.current_page == 0
        # prev (índice 1)
        children[1].disabled = self.current_page == 0
        # next (índice 2)
        children[2].disabled = self.current_page >= self.total_pages - 1
        # last (índice 3)
        children[3].disabled = self.current_page >= self.total_pages - 1

    def _build_embed(self) -> discord.Embed:
        """Constrói o embed da página atual."""
        embed = self.pages[self.current_page]
        # Atualiza o footer com indicador de página
        footer_text = self.msgs["embed_footer"].format(
            current=self.current_page + 1,
            total=self.total_pages,
        )
        if embed.footer.text:
            embed.set_footer(text=footer_text)
        else:
            embed.set_footer(text=footer_text)
        return embed

    async def _go_to_page(self, interaction: discord.Interaction, page: int) -> None:
        """Navega para uma página específica."""
        if 0 <= page < self.total_pages:
            self.current_page = page
            self._update_buttons()
            embed = self._build_embed()
            await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="⏮️", style=discord.ButtonStyle.secondary, row=1)
    async def btn_first(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        """Vai para a primeira página."""
        await self._go_to_page(interaction, 0)

    @discord.ui.button(label="◀️", style=discord.ButtonStyle.primary, row=1)
    async def btn_prev(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        """Vai para a página anterior."""
        await self._go_to_page(interaction, self.current_page - 1)

    @discord.ui.button(label="▶️", style=discord.ButtonStyle.primary, row=1)
    async def btn_next(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        """Vai para a próxima página."""
        await self._go_to_page(interaction, self.current_page + 1)

    @discord.ui.button(label="⏭️", style=discord.ButtonStyle.secondary, row=1)
    async def btn_last(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ) -> None:
        """Vai para a última página."""
        await self._go_to_page(interaction, self.total_pages - 1)

    async def on_timeout(self) -> None:
        """Desabilita os botões quando o menu expira."""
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
    """Sistema de ajuda híbrido (prefixo + slash) com paginação e filtro por permissões."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # =====================================================================
    #   SLASH COMMAND: /help (efêmero no canal)
    # =====================================================================
    @app_commands.command(name="help", description="Exibe a ajuda dos comandos que você pode usar.")
    @app_commands.guild_only()
    async def help_slash(self, interaction: discord.Interaction) -> None:
        """Comando /help — menu paginado efêmero no canal."""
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

    # =====================================================================
    #   PREFIX COMMAND: !help (mensagem temporária no canal)
    # =====================================================================
    @commands.command(name="help", aliases=["ajuda", "comandos"])
    @commands.guild_only()
    async def help_prefix(self, ctx: commands.Context) -> None:
        """Comando !help — menu paginado que some após timeout."""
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

    # =====================================================================
    #   CONSTRUÇÃO DAS PÁGINAS
    # =====================================================================
    def _build_pages(
        self,
        source: discord.Interaction | commands.Context,
        msgs: dict,
    ) -> list[discord.Embed]:
        """
        Constrói as páginas do help, cada uma com no máximo CMDS_PER_PAGE comandos.
        Filtra por permissões do usuário automaticamente.
        """
        # Coleta todos os comandos que o usuário pode usar
        prefix_cmds = self._get_visible_prefix_commands(source, msgs)
        slash_cmds = self._get_visible_slash_commands(source)

        # Cria uma lista plana de tuplas: (categoria, nome_formatado)
        all_entries = []

        prefix_str = self._resolve_prefix(source)
        for cmd in prefix_cmds:
            desc = cmd.short_doc or cmd.help or "Sem descrição."
            formatted = msgs["prefix_format"].format(
                prefix=prefix_str, name=cmd.name, description=desc
            )
            all_entries.append((msgs["category_prefix"].format(prefix=prefix_str), formatted))

        for cmd in slash_cmds:
            full_name = cmd.qualified_name if hasattr(cmd, 'qualified_name') else cmd.name
            desc = cmd.description or "Sem descrição."
            formatted = msgs["slash_format"].format(name=full_name, description=desc)
            all_entries.append((msgs["category_slash"], formatted))

        if not all_entries:
            return []

        # Agrupa por categoria
        categories: dict[str, list[str]] = {}
        for cat, entry in all_entries:
            categories.setdefault(cat, []).append(entry)

        # Constrói as páginas
        pages = []
        current_page = None
        current_count = 0

        for cat_name, entries in categories.items():
            # Cada categoria começa com um cabeçalho
            if current_page is None or current_count + 1 + len(entries) > CMDS_PER_PAGE:
                # Nova página
                current_page = self._new_page(msgs)
                pages.append(current_page)
                current_count = 0

            # Adiciona o campo da categoria
            field_value = "\n".join(entries)
            current_page.add_field(
                name=cat_name,
                value=field_value,
                inline=False,
            )
            current_count += 1 + len(entries)  # cabeçalho + entradas

        return pages

    def _new_page(self, msgs: dict) -> discord.Embed:
        """Cria um novo embed base para uma página."""
        embed = discord.Embed(
            title=msgs["embed_title"],
            description=msgs["embed_description"],
            color=discord.Color.blue(),
        )
        return embed

    # =====================================================================
    #   COLETA DE COMANDOS (FILTRADOS POR PERMISSÃO)
    # =====================================================================
    def _get_visible_prefix_commands(
        self,
        source: discord.Interaction | commands.Context,
        msgs: dict,
    ) -> list[commands.Command]:
        """Retorna comandos de prefixo visíveis para o usuário."""
        visible = []
        for cmd in self.bot.commands:
            if cmd.hidden:
                continue
            if cmd.name in ("help", "jishaku"):
                continue
            if isinstance(source, commands.Context):
                if not self._user_can_use_prefix(cmd, source):
                    continue
            visible.append(cmd)
        return sorted(visible, key=lambda c: c.name)

    def _get_visible_slash_commands(
        self,
        source: discord.Interaction | commands.Context,
    ) -> list[app_commands.Command]:
        """Retorna comandos slash (incluindo subcomandos) visíveis para o usuário."""
        all_flat = self._flatten_slash_commands(self.bot.tree.get_commands())
        visible = []
        for cmd in all_flat:
            if cmd.name.startswith("_"):
                continue
            if isinstance(source, discord.Interaction):
                if not self._user_can_use_slash(cmd, source):
                    continue
            visible.append(cmd)
        return sorted(visible, key=lambda c: c.qualified_name if hasattr(c, 'qualified_name') else c.name)

    def _flatten_slash_commands(
        self,
        commands_list: list[app_commands.Command | app_commands.Group],
    ) -> list[app_commands.Command]:
        """
        Achata a árvore de comandos slash, extraindo subcomandos de Groups.
        Retorna uma lista plana de app_commands.Command.
        """
        result = []
        for cmd in commands_list:
            if isinstance(cmd, app_commands.Group):
                for sub in cmd.commands:
                    result.append(sub)
            else:
                result.append(cmd)
        return result

    # =====================================================================
    #   FILTROS DE PERMISSÃO
    # =====================================================================
    def _user_can_use_slash(
        self,
        cmd: app_commands.Command,
        interaction: discord.Interaction,
    ) -> bool:
        """Verifica se o usuário tem permissão para usar um comando slash."""
        member = interaction.user

        # default_permissions só existe em Command (não em Group)
        if isinstance(cmd, app_commands.Command) and cmd._attr_default_permissions is not None:
            perms = cmd._attr_default_permissions
            if not interaction.channel.permissions_for(member).is_superset(perms):
                return False

        # Executa os checks
        for check in cmd.checks:
            try:
                if not check(interaction):
                    return False
            except Exception:
                return False

        return True

    def _user_can_use_prefix(
        self,
        cmd: commands.Command,
        ctx: commands.Context,
    ) -> bool:
        """Verifica se o usuário tem permissão para usar um comando prefixo."""
        if not cmd.checks:
            return True

        for check in cmd.checks:
            try:
                if not check(ctx):
                    return False
            except Exception:
                return False

        return True

    # =====================================================================
    #   UTILITÁRIOS
    # =====================================================================
    def _resolve_prefix(
        self,
        source: discord.Interaction | commands.Context,
    ) -> str:
        """Resolve o prefixo do servidor, ou fallback '!'."""
        guild = source.guild if source.guild else None
        if guild:
            prefixo = self.bot.config.get(f"prefixos.{guild.id}", None)
            if prefixo:
                return prefixo
        return "!"

    def _get_msgs(self) -> dict:
        """Retorna as mensagens localizadas via BotConfig."""
        return self.bot.config.get_locale("help", DEFAULT_MSGS)

    # =====================================================================
    #   TRATAMENTO DE ERROS (SLASH)
    # =====================================================================
    @help_slash.error
    async def help_slash_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        """Tratamento de erros do /help."""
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

    # =====================================================================
    #   TRATAMENTO DE ERROS (PREFIXO)
    # =====================================================================
    @help_prefix.error
    async def help_prefix_error(
        self,
        ctx: commands.Context,
        error: commands.CommandError,
    ) -> None:
        """Tratamento de erros do !help."""
        msgs = self._get_msgs()

        if isinstance(error, commands.NoPrivateMessage):
            msg = msgs["no_dm"]
        else:
            logger.error(f"Erro no !help: {error}", exc_info=True)
            msg = msgs["error_generic"]

        await ctx.send(msg, delete_after=15)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(HelpCog(bot))