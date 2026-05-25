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
    # Bloqueia o uso em DMs direto na API do Discord
    @app_commands.guild_only() 
    # Esconde visualmente o comando de quem não tem permissão de gerenciar mensagens
    @app_commands.default_permissions(manage_messages=True) 
    # Trava a execução caso o usuário tente burlar a interface
    @app_commands.checks.has_permissions(manage_messages=True)
    async def clear(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100] = 20):

        # Só quem pediu a limpeza vê que a Saka está processando
        await interaction.response.defer(ephemeral=True)

        # Checagem de segurança redundante: Garante que estamos num servidor e num canal de texto válido
        if not interaction.guild or not isinstance(interaction.channel, discord.abc.Messageable):
            await interaction.followup.send("❌ Eu só posso limpar mensagens em canais de texto de servidores, baka!", ephemeral=True)
            return

        try:
            # Executa a limpeza
            deleted = await interaction.channel.purge(limit=amount)

            # Resposta de sucesso (Efêmera + Personalidade)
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
        msg = "❌ Ops! Algo deu errado ao tentar executar este comando."

        # Define a mensagem de erro específica
        if isinstance(error, app_commands.MissingPermissions):
            msg = "💢 Quem você pensa que é? Você não tem permissão para me dar ordens de limpeza! Hmph!!"
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg = "⏳ Calma lá! Eu acabei de varrer o chão, espere um pouco para pedir de novo."
        else:
            logger.error(f"Erro não tratado no comando /clear: {error}", exc_info=True)

        # Responde o erro de forma 100% efêmera
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(Util(bot))