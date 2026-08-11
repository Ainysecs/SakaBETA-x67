import logging
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.help')

DEFAULT_MSGS = {
    "embed_title": "Central de Ajuda da mana Saka!",
    "embed_description": "Todos os comandos que você pode usar neste servidor. Não se acostume — sou diva, não manual de instruções. 😵‍💫",
    "embed_footer": "Página {current}/{total}",
    "category_slash": "Comandos Slash (/)",
    "no_commands": "Você não tem permissão para usar comando nenhum. Peça com \"carinho\" para o admin! 🙄💢",
    "slash_format": "`/{name}` — {description}",
    "timeout": "Este menu expirou. Use o comando novamente para abrir uma nova ajuda.",
    "error_generic": "Ocorreu um erro ao exibir a ajuda.",
}


class HelpView(discord.ui.View):
    """View com botões de navegação e timeout."""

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
    """Comando /help com paginação automática — somente slash."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # =====================================================================
    # MÉTODO AUXILIAR
    # =====================================================================
    def _get_msgs(self) -> dict:
        """
        Retorna as mensagens localizadas para o módulo de ajuda.
        """
        return self.bot.config.get_locale("moderation.help", DEFAULT_MSGS)

    # =====================================================================
    # CONSTRUÇÃO DAS PÁGINAS
    # =====================================================================
    async def _build_pages(self, interaction: discord.Interaction) -> tuple[list[discord.Embed], str]:
        """Constrói as páginas a partir dos comandos slash disponíveis no servidor."""
        msgs = self._get_msgs()

        # Obtém os comandos slash registrados para esta guild (ou globais se DM)
        if interaction.guild:
            tree = self.bot.tree
            # guild_commands já retorna os comandos visíveis para o membro
            cmds = await tree.fetch_commands(guild=interaction.guild)
        else:
            cmds = await self.bot.tree.fetch_commands()  # DM: comandos globais

        # Se não há comandos disponíveis (ou o usuário não pode ver nenhum)
        if not cmds:
            embed = discord.Embed(
                title=msgs["embed_title"],
                description=msgs["no_commands"],
                color=discord.Color.red(),
            )
            embed.set_footer(text=msgs["embed_footer"].format(current=1, total=1))
            return [embed], msgs["timeout"]

        # Formata cada comando
        lines = []
        for cmd in cmds:
            # Ignora comandos que não são do tipo chat input (slash)
            if cmd.type != discord.AppCommandType.chat_input:
                continue
            name = cmd.name
            desc = cmd.description or "Sem descrição."
            lines.append(msgs["slash_format"].format(name=name, description=desc))

        if not lines:
            embed = discord.Embed(
                title=msgs["embed_title"],
                description=msgs["no_commands"],
                color=discord.Color.red(),
            )
            embed.set_footer(text=msgs["embed_footer"].format(current=1, total=1))
            return [embed], msgs["timeout"]

        # Paginação
        pages = []
        current_desc = ""
        for line in lines:
            if len(line) > 4096:
                continue
            if len(current_desc) + len(line) + 1 > 4096:
                embed = discord.Embed(
                    title=msgs["category_slash"],
                    description=current_desc.strip(),
                    color=discord.Color.blurple(),
                )
                pages.append(embed)
                current_desc = line + "\n"
            else:
                current_desc += line + "\n"

        if current_desc:
            embed = discord.Embed(
                title=msgs["category_slash"],
                description=current_desc.strip(),
                color=discord.Color.blurple(),
            )
            pages.append(embed)

        # Página introdutória no início
        intro = discord.Embed(
            title=msgs["embed_title"],
            description=msgs["embed_description"],
            color=discord.Color.blurple(),
        )
        all_pages = [intro] + pages

        # Numeração no rodapé
        total = len(all_pages)
        for i, page in enumerate(all_pages):
            page.set_footer(text=msgs["embed_footer"].format(current=i + 1, total=total))

        return all_pages, msgs["timeout"]

    # =====================================================================
    # COMANDO SLASH
    # =====================================================================
    @app_commands.command(name="help", description="Mostra o menu de ajuda com todos os comandos disponíveis.")
    async def help_command(self, interaction: discord.Interaction):
        """Comando /help efêmero e paginado."""
        try:
            pages, timeout_text = await self._build_pages(interaction)
        except Exception as e:
            logger.error(f"Erro ao construir páginas do help: {e}", exc_info=True)
            await interaction.response.send_message(self._get_msgs()["error_generic"], ephemeral=True)
            return

        view = HelpView(pages, timeout_text, timeout=120.0)

        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)
        view.message = await interaction.original_response()

    # =====================================================================
    # TRATAMENTO DE ERROS DO COMANDO
    # =====================================================================
    @help_command.error
    async def help_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self._get_msgs()
        msg_final = msgs["error_generic"]

        # Tratamentos específicos (se necessário)
        # Por enquanto, qualquer erro cai aqui
        logger.error(f"Erro no /help: {error}", exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))