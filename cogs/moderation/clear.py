import logging
import datetime
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.clear')

class ModerationCog(commands.Cog):
    """Módulo de Moderação e Limpeza."""
    
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _get_msgs(self) -> dict:
        """Busca os textos de moderação baseados no idioma global da Saka."""
        if not hasattr(self.bot, 'config'):
            return {}
        idioma = self.bot.config.get("saka.idioma_base", "pt_br")
        # Assumindo que você crie um arquivo clear.yml ou uma seção "clear" no config de moderação
        return self.bot.config.get(f"locales.{idioma}.moderation.clear", {})

    @app_commands.command(name="clear", description="[MOD] Faz a Saka limpar a bagunça do chat.")
    @app_commands.describe(amount="Quantas mensagens você quer que eu apague? (1-100)")
    @app_commands.guild_only() 
    @app_commands.default_permissions(manage_messages=True) 
    @app_commands.checks.has_permissions(manage_messages=True)
    @app_commands.checks.bot_has_permissions(manage_messages=True, read_message_history=True)
    @app_commands.checks.cooldown(1, 10.0, key=lambda i: i.user.id)
    async def clear(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100] = 20):
        
        # Defer imediato para evitar que a interação expire durante grandes faxinas
        await interaction.response.defer(ephemeral=True)

        msgs = self._get_msgs()
        
        if not isinstance(interaction.channel, discord.abc.Messageable):
            texto = msgs.get("invalid_channel", "❌ Apenas canais de texto podem ser limpos.")
            await interaction.followup.send(texto, ephemeral=True)
            return

        # Discord não permite apagar mensagens com mais de 14 dias em lote via API
        limite_14_dias = discord.utils.utcnow() - datetime.timedelta(days=14)

        try:
            deleted = await interaction.channel.purge(
                limit=amount,
                check=lambda m: m.created_at > limite_14_dias
            )

            if not deleted:
                texto = msgs.get("no_messages", "🙄 Nenhum lixo recente encontrado (limite de 14 dias).")
                await interaction.followup.send(texto, ephemeral=True)
                return

            # Substitui dinamicamente o número de mensagens apagadas
            texto_sucesso = msgs.get("success", "🧹 Apaguei **{count}** mensagens.").replace("{count}", str(len(deleted)))
            await interaction.followup.send(texto_sucesso, ephemeral=True)
            
            logger.info(f"🧹 Faxina: {len(deleted)} msgs em #{interaction.channel.name} por {interaction.user.name}")

        except Exception as e:
            logger.error(f"Erro crítico no clear: {e}", exc_info=True)
            texto = msgs.get("error_internal", "❌ Erro interno ao tentar limpar o chat.")
            await interaction.followup.send(texto, ephemeral=True)

    # ==========================================
    # TRATAMENTO DE ERROS DO COMANDO
    # ==========================================
    @clear.error
    async def clear_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self._get_msgs()
        msg_final = msgs.get("error_generic", "❌ Ops! Algo deu errado ao executar este comando.")

        if isinstance(error, app_commands.MissingPermissions):
            msg_final = msgs.get("err_missing_perms", "💢 Você não tem permissão de Gerenciar Mensagens para me dar ordens!")
        elif isinstance(error, app_commands.BotMissingPermissions):
            msg_final = msgs.get("err_bot_perms", "🚨 Eu não tenho permissão de `Gerenciar Mensagens` ou histórico neste canal.")
        elif isinstance(error, app_commands.CommandOnCooldown):
            base_text = msgs.get("err_cooldown", "⏳ Espere {time}s para pedir de novo.")
            msg_final = base_text.replace("{time}", f"{error.retry_after:.1f}")
        else:
            logger.error(f"Erro não tratado no /clear: {error}", exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(ModerationCog(bot))
