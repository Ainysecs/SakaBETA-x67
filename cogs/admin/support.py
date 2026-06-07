import os
import discord
import logging
from discord.ext import commands
from discord import app_commands, ui

logger = logging.getLogger('saka.cogs.support')

class ViewSAC(ui.View):
    def __init__(self, bot: commands.Bot):
        super().__init__(timeout=None)
        self.bot = bot

    def _get_msg(self, path: str, default: str = "Erro de tradução") -> str:
        caminho_completo = f"locales.pt_br.admin.support.{path}"
        return str(self.bot.config.get(caminho_completo, default))

    @ui.button(label="Falar com Suporte", style=discord.ButtonStyle.green, custom_id="sac_atendente_btn_v1")
    async def confirm(self, interaction: discord.Interaction, button: ui.Button):
        msg = self._get_msg("responses.atendente_ativado", "✅ Aguarde, um atendente (não) foi chamado.")
        await interaction.response.send_message(msg, ephemeral=True)

    @ui.button(label="Desistir", style=discord.ButtonStyle.danger, custom_id="sac_desistir_btn_v1")
    async def cancel(self, interaction: discord.Interaction, button: ui.Button):
        msg = self._get_msg("responses.desistencia", "❌ Solicitação cancelada.")
        await interaction.response.send_message(msg, ephemeral=True)

class Support(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        self.bot.add_view(ViewSAC(self.bot))

    def _get_msg(self, path: str, default: str = "Erro de tradução") -> str:
        caminho_completo = f"locales.pt_br.admin.support.{path}"
        return str(self.bot.config.get(caminho_completo, default))

    @app_commands.command(name="support", description="[ADMIN] Inicia o painel de suporte")
    @app_commands.default_permissions(manage_guild=True) 
    async def support(self, interaction: discord.Interaction):
        try:
            canal_id = int(os.getenv('SUPPORT_CHANNEL_ID', '0'))
        except ValueError:
            logger.error("A variável de ambiente SUPPORT_CHANNEL_ID contém caracteres inválidos. Assumindo 0.")
            canal_id = 0

        if canal_id and interaction.channel.id != canal_id:
            msg_bruta = self._get_msg("responses.erro_canal", "❌ Este comando só pode ser usado no canal <#{canal_id}>.")
            msg_formatada = msg_bruta.format(canal_id=canal_id)
            await interaction.response.send_message(msg_formatada, ephemeral=True)
            return

        embed = discord.Embed(
            title=self._get_msg("embeds.title", "🎯 Saka - Sistema de Suporte"),
            description=self._get_msg("responses.painel_suporte", "Clique no botão abaixo para iniciar o atendimento."),
            color=discord.Color.blue()
        )

        await interaction.response.send_message(embed=embed, view=ViewSAC(self.bot))

    @support.error
    async def support_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.MissingPermissions):
            msg = self._get_msg("errors.not_authorized", "⛔ Você não tem permissão para gerenciar o servidor.")
            
            if not interaction.response.is_done():
                await interaction.response.send_message(msg, ephemeral=True)
            else:
                await interaction.followup.send(msg, ephemeral=True)
        else:
            logger.error(f"Erro no comando /support: {error}", exc_info=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(Support(bot))
