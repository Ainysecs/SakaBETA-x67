import logging
import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.clear')

class Util(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="clear", description="Faz a Saka limpar a bagunça do chat.")
    @app_commands.describe(amount="Quantas mensagens você quer que eu apague? (1-100)")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(manage_messages=True)
    # === LIMITADOR NATIVO DE UI ===
    # O app_commands.Range impede que o usuário mande números fora do limite!
    async def clear(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100] = 20):

        # Defer efêmero: Só quem pediu a limpeza vê que a Saka está apagando
        await interaction.response.defer(ephemeral=True)

        try:
            # O purge no canal (limit=amount já é suficiente no modo slash command)
            deleted = await interaction.channel.purge(limit=amount)

            # === PERSONALIDADE DA SAKA ===
            await interaction.followup.send(
                f"🧹 *Ugh*... Terminei de limpar a bagunça de vocês. Apaguei **{len(deleted)}** mensagens.\n"
                f"E não se acostume com isso, seu folgado! 💅",
                ephemeral=True
            )
            logger.info(f"🧹 Faxina concluída: {len(deleted)} msgs em #{interaction.channel.name} por {interaction.user.name}")

        except discord.Forbidden:
            await interaction.followup.send(
                "🚨 B-Baka! Eu não tenho permissão de `Gerenciar Mensagens` neste canal. Ajuste meus cargos antes de me dar ordens!",
                ephemeral=True
            )
        except discord.HTTPException as e:
            logger.warning(f"Erro HTTP/14 dias no clear: {e}")
            await interaction.followup.send(
                "🙄 Aconteceu um erro. Lembre-se: O Discord não me deixa apagar em massa mensagens com mais de **14 dias** de idade!",
                ephemeral=True
            )
        except Exception as e:
            logger.error(f"Erro crítico no clear: {e}", exc_info=True)
            await interaction.followup.send(
                "❌ Um erro interno e bizarro aconteceu enquanto eu tentava limpar o chat.",
                ephemeral=True
            )

    # === TRATAMENTO DE ERROS DO SLASH COMMAND ===
    @clear.error
    async def clear_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        # A mensagem muda baseada no erro detectado
        if isinstance(error, app_commands.MissingPermissions):
            msg = "💢 Quem você pensa que é? Você não tem permissão para me dar ordens de limpeza! Hmph!!"
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg = "⏳ Calma lá! Eu acabei de varrer o chão, espere um pouco para pedir de novo."
        else:
            logger.error(f"Erro não tratado no comando /clear: {error}", exc_info=True)
            msg = "❌ Ops! Algo deu errado ao tentar executar este comando."

        # Proteção para garantir que o bot não dê erro ao tentar responder um defer vencido
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(Util(bot))
