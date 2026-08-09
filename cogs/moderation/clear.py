import logging
import datetime
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.clear')

# =====================================================================
# O método get_locale() do BotConfig combina esse dicionário com o conteúdo 
# dos arquivos d0 locale (YAML/JSON/etc.).
# =====================================================================
DEFAULT_MSGS = {
    "invalid_channel": "❌ Apenas canais de texto podem ser limpos.",
    "no_messages": "🙄 Nenhum lixo recente encontrado (limite de 14 dias).",
    "success": "🧹 Apaguei **{count}** mensagens.",
    "error_internal": "❌ Erro interno ao tentar limpar o chat.",
    "error_generic": "❌ Ops! Algo deu errado ao executar este comando.",
    "err_missing_perms": "💢 Você não tem permissão de Gerenciar Mensagens para me dar ordens!",
    "err_bot_perms": "🚨 Eu não tenho permissão de `Gerenciar Mensagens` ou histórico neste canal.",
    "err_cooldown": "⏳ Espere {time}s para pedir de novo.",
}
# =====================================================================

class ModerationCog(commands.Cog):
    """Módulo de Moderação e Limpeza."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # =====================================================================
    # MÉTODO AUXILIAR
    # =====================================================================
    def _get_msgs(self) -> dict:
        """
        Retorna as mensagens localizadas para o módulo de moderação/clear.
        """
        return self.bot.config.get_locale("moderation.clear", DEFAULT_MSGS)
    # ===

    @app_commands.command(name="clear", description="[MOD] Faz a Saka limpar a bagunça do chat.")
    @app_commands.describe(amount="Quantas mensagens você quer que eu extermine? (1-100)")
    @app_commands.guild_only() 
    @app_commands.default_permissions(manage_messages=True) 
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.checks.bot_has_permissions(manage_messages=True, read_message_history=True)
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: i.user.id)
    async def clear(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100] = 20):
        await interaction.response.defer(ephemeral=True)

        # ================================================================
        # OBTENDO AS MENSAGENS LOCALIZADA
        # ================================================================
        msgs = self._get_msgs()
        

        if not isinstance(interaction.channel, discord.abc.Messageable):
            await interaction.followup.send(msgs["invalid_channel"], ephemeral=True)
            return

        limite_14_dias = discord.utils.utcnow() - datetime.timedelta(days=14)

        try:
            deleted = await interaction.channel.purge(
                limit=amount,
                check=lambda m: m.created_at > limite_14_dias
            )

            if not deleted:
                await interaction.followup.send(msgs["no_messages"], ephemeral=True)
                return

            texto_sucesso = msgs["success"].replace("{count}", str(len(deleted)))
            await interaction.followup.send(texto_sucesso, ephemeral=True)
            
            logger.info(f"🧹 Faxina: {len(deleted)} msgs em #{interaction.channel.name} por {interaction.user.name}")

        except Exception as e:
            logger.error(f"Erro crítico no clear: {e}", exc_info=True)
            await interaction.followup.send(msgs["error_internal"], ephemeral=True)

    # ==========================================
    # TRATAMENTO DE ERROS DO COMANDO
    # ==========================================
    @clear.error
    async def clear_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self._get_msgs()
        msg_final = msgs["error_generic"]

        if isinstance(error, app_commands.MissingPermissions):
            msg_final = msgs["err_missing_perms"]
        elif isinstance(error, app_commands.BotMissingPermissions):
            msg_final = msgs["err_bot_perms"]
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg_final = msgs["err_cooldown"].replace("{time}", f"{error.retry_after:.1f}")
        else:
            logger.error(f"Erro não tratado no /clear: {error}", exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
