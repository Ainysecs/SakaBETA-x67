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
    "embed_title": "Central de Ajuda",
    "embed_description": "Aqui estão os comandos disponíveis.",
    "embed_footer": "Use /comando ou o prefixo do servidor.",
    "field_prefix_name": "Comandos de Prefixo (!)",
    "field_prefix_value": "Nenhum comando disponível.",
    "field_slash_name": "Comandos Slash (/)",
    "field_slash_value": "Nenhum comando disponível.",
    "command_format": "`{prefix}{name}` — {description}",
    "slash_format": "`/{name}` — {description}",
    "dm_title": "Ajuda na sua DM",
    "dm_description": "A ajuda foi enviada na sua DM.",
    "dm_error": "Não foi possível enviar a DM. Verifique suas configurações de privacidade.",
    "error_generic": "Erro ao exibir a ajuda.",
    "no_dm": "Este comando não pode ser usado em DMs.",
}
# =====================================================================


class HelpCog(commands.Cog):
    """Sistema de ajuda híbrido (prefixo + slash)."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # =====================================================================
    #   SLASH COMMAND: /help
    # =====================================================================
    @app_commands.command(name="help", description="Exibe a ajuda dos comandos.")
    @app_commands.guild_only()
    @app_commands.describe(command="Nome do comando para obter ajuda específica (opcional).")
    async def help_slash(
        self,
        interaction: discord.Interaction,
        command: Optional[str] = None,
    ) -> None:
        """Comando /help — envia ajuda na DM ou no canal."""
        await interaction.response.defer(ephemeral=True)

        msgs = self._get_msgs()

        embed = self._build_help_embed(interaction, msgs, command)

        try:
            await interaction.user.send(embed=embed)
            await interaction.followup.send(msgs["dm_description"], ephemeral=True)
        except discord.Forbidden:
            await interaction.followup.send(msgs["dm_error"], ephemeral=True)
            return

        logger.info(f"Ajuda enviada para {interaction.user.name} via /help")

    # =====================================================================
    #   PREFIX COMMAND: !help
    # =====================================================================
    @commands.command(name="help", aliases=["ajuda", "comandos"])
    @commands.guild_only()
    async def help_prefix(
        self,
        ctx: commands.Context,
        *,
        command: Optional[str] = None,
    ) -> None:
        """Comando !help — envia ajuda na DM de quem chamou."""
        msgs = self._get_msgs()

        embed = self._build_help_embed(ctx, msgs, command)

        try:
            await ctx.author.send(embed=embed)
            if not isinstance(ctx.channel, discord.DMChannel):
                await ctx.send(msgs["dm_description"], delete_after=10)
        except discord.Forbidden:
            await ctx.send(msgs["dm_error"], delete_after=10)
            return

        logger.info(f"Ajuda enviada para {ctx.author.name} via !help")

    # =====================================================================
    #   LÓGICA CENTRAL DO EMBED (compartilhada entre prefixo e slash)
    # =====================================================================
    def _build_help_embed(
        self,
        source: discord.Interaction | commands.Context,
        msgs: dict,
        command: Optional[str] = None,
    ) -> discord.Embed:
        """Constrói o embed de ajuda com todos os comandos disponíveis."""

        embed = discord.Embed(
            title=msgs["embed_title"],
            description=msgs["embed_description"],
            color=discord.Color.blue(),
        )
        embed.set_footer(text=msgs["embed_footer"])

        # Se um comando específico foi solicitado, mostre detalhes dele
        if command:
            self._add_command_detail(embed, source, command)
            return embed

        # Caso contrário, liste todos os comandos (prefixo + slash)
        self._add_prefix_commands(embed, source, msgs)
        self._add_slash_commands(embed, msgs)

        return embed

    def _add_prefix_commands(
        self,
        embed: discord.Embed,
        source: discord.Interaction | commands.Context,
        msgs: dict,
    ) -> None:
        """Adiciona ao embed a lista de comandos de prefixo (!)."""

        # Obtém o prefixo atual (pode variar por servidor)
        prefix = self._resolve_prefix(source)

        prefix_cmds = [
            cmd for cmd in self.bot.commands
            if not cmd.hidden and cmd.name != "help"
        ]

        if not prefix_cmds:
            embed.add_field(
                name=msgs["field_prefix_name"],
                value=msgs["field_prefix_value"],
                inline=False,
            )
            return

        lines = []
        for cmd in sorted(prefix_cmds, key=lambda c: c.name):
            desc = cmd.short_doc or cmd.help or "Sem descrição."
            lines.append(
                msgs["command_format"].format(
                    prefix=prefix, name=cmd.name, description=desc
                )
            )

        embed.add_field(
            name=msgs["field_prefix_name"],
            value="\n".join(lines),
            inline=False,
        )

    def _add_slash_commands(self, embed: discord.Embed, msgs: dict) -> None:
        """Adiciona ao embed a lista de comandos slash (/)."""

        slash_cmds = [
            cmd for cmd in self.bot.tree.get_commands()
            if not cmd.name.startswith("_")
        ]

        if not slash_cmds:
            embed.add_field(
                name=msgs["field_slash_name"],
                value=msgs["field_slash_value"],
                inline=False,
            )
            return

        lines = []
        for cmd in sorted(slash_cmds, key=lambda c: c.name):
            desc = cmd.description or "Sem descrição."
            lines.append(
                msgs["slash_format"].format(name=cmd.name, description=desc)
            )

        embed.add_field(
            name=msgs["field_slash_name"],
            value="\n".join(lines),
            inline=False,
        )

    def _add_command_detail(
        self,
        embed: discord.Embed,
        source: discord.Interaction | commands.Context,
        command_name: str,
    ) -> None:
        """Adiciona detalhes de um comando específico (futuro)."""
        # Por enquanto, apenas altera o título
        embed.title = f"Ajuda: {command_name}"
        embed.description = "Detalhes do comando em breve."

    # =====================================================================
    #   UTILITÁRIOS
    # =====================================================================
    def _resolve_prefix(self, source: discord.Interaction | commands.Context) -> str:
        """Resolve o prefixo do servidor, ou fallback '!'."""
        if isinstance(source, commands.Context):
            if source.guild:
                guild_id = source.guild.id
                prefixo = self.bot.config.get(f"prefixos.{guild_id}", None)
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