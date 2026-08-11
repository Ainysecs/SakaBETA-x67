import logging
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.help')

DEFAULT_MSGS = {
    "embed_title": "Central de Ajuda",
    "embed_description": "Lista de comandos disponíveis neste servidor.",
    "embed_footer": "Página {current}/{total}",
    "category_slash": "Comandos Slash (/)",
    "category_prefix": "Comandos de Prefixo ({prefix})",
    "no_commands": "Nenhum comando disponível para você.",
    "slash_format": "`/{name}` — {description}",
    "prefix_format": "`{prefix}{name}` — {description}",
    "page_indicator": "Página {current} de {total}",
    "timeout": "Menu expirado. Use /help novamente.",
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
    """Comando /help com paginação automática."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_msgs(self) -> dict:
        """Retorna as mensagens localizadas para o módulo de ajuda."""
        try:
            if hasattr(self.bot, 'config') and hasattr(self.bot.config, 'get_locale'):
                msgs = self.bot.config.get_locale("help", DEFAULT_MSGS)
                logger.debug(f"Locale carregado: {list(msgs.keys())}")
                return msgs
            else:
                logger.warning("Sistema de config não encontrado, usando defaults")
                return DEFAULT_MSGS
        except Exception as e:
            logger.error(f"Erro ao carregar locale: {e}", exc_info=True)
            return DEFAULT_MSGS

    def _user_has_permissions(self, member: discord.Member, permissions: discord.Permissions) -> bool:
        """
        Verifica se o membro possui as permissões exigidas por um comando.
        Leva em conta o dono do bot e administrador.
        """
        if member.guild_permissions.administrator:
            return True
        # Compara as permissões exigidas com as que o membro tem
        return (member.guild_permissions.value & permissions.value) == permissions.value

    async def _filter_commands(self, interaction: discord.Interaction, cmds: list[app_commands.AppCommand]) -> list[app_commands.AppCommand]:
        """
        Filtra os comandos com base nas permissões do membro.
        """
        if not interaction.guild:
            return cmds  # Na DM, todos os comandos globais são visíveis

        member = interaction.user
        # Dono do bot sempre vê tudo
        if await self.bot.is_owner(member):
            return cmds

        filtered = []
        for cmd in cmds:
            # Comandos sem restrição de permissão: todos veem
            if cmd.default_member_permissions is None:
                filtered.append(cmd)
                continue

            # Verifica se o membro tem as permissões exigidas
            if self._user_has_permissions(member, cmd.default_member_permissions):
                filtered.append(cmd)

        return filtered

    async def _build_pages(self, interaction: discord.Interaction) -> tuple[list[discord.Embed], str]:
        """Constrói as páginas a partir dos comandos disponíveis."""
        msgs = self._get_msgs()
        
        # Obtém comandos slash
        if interaction.guild:
            slash_cmds = await self.bot.tree.fetch_commands(guild=interaction.guild)
        else:
            slash_cmds = await self.bot.tree.fetch_commands()
        
        # Filtra por permissão e tipo
        slash_cmds = await self._filter_commands(interaction, slash_cmds)
        slash_cmds = [cmd for cmd in slash_cmds if cmd.type == discord.AppCommandType.chat_input]
        
        # Obtém comandos de prefixo (se existirem)
        prefix_cmds = []
        if hasattr(self.bot, 'prefix_commands'):
            prefix_cmds = [
                cmd for cmd in self.bot.prefix_commands 
                if not cmd.hidden
            ]
        
        # Se não há comandos
        if not slash_cmds and not prefix_cmds:
            embed = discord.Embed(
                title=msgs["embed_title"],
                description=msgs["no_commands"],
                color=discord.Color.red(),
            )
            embed.set_footer(text=msgs["page_indicator"].format(current=1, total=1))
            return [embed], msgs["timeout"]
        
        # Formata comandos slash
        slash_lines = []
        for cmd in slash_cmds:
            name = cmd.name
            desc = cmd.description or "Sem descrição."
            slash_lines.append(msgs["slash_format"].format(name=name, description=desc))
        
        # Formata comandos de prefixo
        prefix_lines = []
        prefix = getattr(self.bot, 'command_prefix', 's!')
        for cmd in prefix_cmds:
            name = cmd.name
            desc = cmd.description or "Sem descrição."
            prefix_lines.append(
                msgs["prefix_format"].format(prefix=prefix, name=name, description=desc)
            )
        
        # Paginação
        pages = []
        
        # Página introdutória
        intro = discord.Embed(
            title=msgs["embed_title"],
            description=msgs["embed_description"],
            color=discord.Color.blurple(),
        )
        pages.append(intro)
        
        # Páginas de comandos slash
        if slash_lines:
            current_desc = ""
            for line in slash_lines:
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
        
        # Páginas de comandos de prefixo
        if prefix_lines:
            current_desc = ""
            for line in prefix_lines:
                if len(current_desc) + len(line) + 1 > 4096:
                    embed = discord.Embed(
                        title=msgs["category_prefix"].format(prefix=prefix),
                        description=current_desc.strip(),
                        color=discord.Color.blurple(),
                    )
                    pages.append(embed)
                    current_desc = line + "\n"
                else:
                    current_desc += line + "\n"
            
            if current_desc:
                embed = discord.Embed(
                    title=msgs["category_prefix"].format(prefix=prefix),
                    description=current_desc.strip(),
                    color=discord.Color.blurple(),
                )
                pages.append(embed)
        
        # Numeração usando page_indicator do YAML
        total = len(pages)
        for i, page in enumerate(pages):
            page.set_footer(text=msgs["page_indicator"].format(current=i + 1, total=total))
        
        return pages, msgs["timeout"]

    @app_commands.command(name="help", description="Mostra o menu de ajuda com todos os comandos disponíveis.")
    async def help_command(self, interaction: discord.Interaction):
        """Comando /help efêmero e paginado."""
        try:
            pages, timeout_text = await self._build_pages(interaction)
        except Exception as e:
            logger.error(f"Erro ao construir páginas do help: {e}", exc_info=True)
            msgs = self._get_msgs()
            await interaction.response.send_message(msgs["error_generic"], ephemeral=True)
            return

        view = HelpView(pages, timeout_text, timeout=120.0)
        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)
        view.message = await interaction.original_response()

    @help_command.error
    async def help_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self._get_msgs()
        msg_final = msgs["error_generic"]
        logger.error(f"Erro no /help: {error}", exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))