import logging
import discord
from discord import app_commands
from discord.ext import commands
from pathlib import Path
from collections import defaultdict

logger = logging.getLogger('saka.cogs.cogs_manager')

DEFAULT_MSGS = {
    "status.online": "✅ `{modulo}`",
    "status.offline": "❌ `{modulo}`",
    "embeds.title": "📊 Painel de Módulos",
    "embeds.folder": "📁 {pasta}",
    "embeds.footer": "{online}/{total} módulos carregados",
    "responses.relatorio_sucesso": "📋 Relatório gerado com sucesso!",
    "errors.dir_not_found": "❌ O diretório 'cogs' não foi encontrado.",
    "errors.no_categories": "Nenhum módulo encontrado.",
    "errors.corte_lista": "\n... (lista truncada)",
    "errors.not_owner": "❌ Apenas o dono do bot pode usar este comando.",
    "errors.generic_error": "❌ Ocorreu um erro ao gerar o relatório."
}

class CogsManager(commands.Cog):
    """Módulo de Gerenciamento e Monitoramento de Cogs."""
    
    MAX_EMBED_FIELD_LENGTH = 1024

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.cogs_dir = Path("cogs")

    # =====================================================================
    # MÉTODO AUXILIAR
    # =====================================================================
    def _get_msgs(self) -> dict:
        """
        Retorna as mensagens localizadas para o módulo de gerenciamento de cogs.
        """
        return self.bot.config.get_locale("admin.cogs_manager", DEFAULT_MSGS)

    # =====================================================================
    # COMANDO: /cogs
    # =====================================================================
    @app_commands.command(name="cogs", description="[DEV] Painel detalhado com o status de todos os módulos")
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.cooldown(1, 15.0, key=lambda i: i.user.id)
    async def cogs(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)

        msgs = self._get_msgs()

        if not self.cogs_dir.exists() or not self.cogs_dir.is_dir():
            logger.warning("O diretório 'cogs' não foi encontrado durante a execução do comando /cogs.")
            await interaction.followup.send(msgs["errors.dir_not_found"], ephemeral=True)
            return

        carregados = set(self.bot.extensions.keys())
        categorias: dict[str, list[str]] = defaultdict(list)
        total_online = 0
        total_encontrados = 0

        for path in self.cogs_dir.rglob("*.py"):
            if path.name == "__init__.py" or path.name.startswith("_"):
                continue

            modulo = ".".join(path.with_suffix("").parts)
            nome_pasta = path.parent.name.capitalize() if path.parent != self.cogs_dir else "Raiz"

            total_encontrados += 1
            if modulo in carregados:
                categorias[nome_pasta].append(msgs["status.online"].format(modulo=modulo))
                total_online += 1
            else:
                categorias[nome_pasta].append(msgs["status.offline"].format(modulo=modulo))

        embed = discord.Embed(
            title=msgs["embeds.title"],
            color=discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )

        if not categorias:
            embed.description = msgs["errors.no_categories"]
        else:
            mensagem_corte = msgs["errors.corte_lista"]
            for pasta, modulos in categorias.items():
                valor_field = ""

                for mod in modulos:
                    if len(valor_field) + len(mod) + len(mensagem_corte) + 1 > self.MAX_EMBED_FIELD_LENGTH:
                        valor_field += mensagem_corte
                        break
                    valor_field += f"{mod}\n"

                nome_field = msgs["embeds.folder"].format(pasta=pasta)
                embed.add_field(name=nome_field, value=valor_field.strip(), inline=False)

        footer_text = msgs["embeds.footer"].format(online=total_online, total=total_encontrados)
        embed.set_footer(text=footer_text)

        logger.info(f"📊 Relatório de módulos gerado por {interaction.user.name}")

        await interaction.followup.send(
            content=msgs["responses.relatorio_sucesso"],
            embed=embed,
            ephemeral=True
        )

    # ==========================================
    # TRATAMENTO DE ERROS
    # ==========================================
    @cogs.error
    async def cogs_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self._get_msgs()
        msg_final = msgs["errors.generic_error"]

        if isinstance(error, app_commands.MissingPermissions):
            msg_final = msgs["errors.not_owner"]
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg_final = msgs["errors.not_owner"]  # Ou crie uma mensagem específica para cooldown
        else:
            logger.error(f"Erro não tratado no /cogs: {error}", exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(CogsManager(bot))