import logging
import discord
from discord.ext import commands
from discord import app_commands

logger = logging.getLogger('saka.cogs.reload')

# === VERIFICAÇÃO DE SEGURANÇA ===
# Impede que qualquer um que não seja VOCÊ use o comando Slash
async def is_bot_owner(interaction: discord.Interaction) -> bool:
    return await interaction.client.is_owner(interaction.user)

class Developer(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    # ==========================================
    # 1. SLASH COMMAND COM AUTOCOMPLETE
    # ==========================================
    @app_commands.command(name="reload", description="[DEV] Recarrega os módulos da Saka.")
    @app_commands.describe(cog="Nome do módulo (ou 'all' para todos)")
    @app_commands.check(is_bot_owner) # <--- SÓ O DONO PODE USAR
    async def reload(self, interaction: discord.Interaction, cog: str = "all"):

        # Defer efêmero
        await interaction.response.defer(ephemeral=True)

        try:
            if cog.lower() == "all":
                extensions = list(self.bot.extensions.keys())
                for ext in extensions:
                    await self.bot.reload_extension(ext)
                # Saka Tsundere Mode
                msg = f"🔄 *Ufa...* Troquei de roupa e reiniciei todos os meus **{len(extensions)}** módulos. Vê se não quebra mais nada no meu código, ok? 💅"
            else:
                cog_path = f"cogs.{cog}" if not cog.startswith("cogs.") else cog
                await self.bot.reload_extension(cog_path)
                msg = f"✅ Tá, tá... Recarreguei o módulo `{cog_path}`. Satisfeito, seu nerd? 🙄"

            await interaction.followup.send(msg)
            logger.info(f"🔄 Reload concluído: {cog} por {interaction.user.name}")

        except Exception as e:
            error_msg = f"❌ B-Baka! Seu código tá todo quebrado! Olha esse erro ao tentar carregar `{cog}`:\n```py\n{e}\n```"
            await interaction.followup.send(error_msg)
            logger.error(f"Erro de reload no módulo {cog}: {e}")

    @reload.autocomplete("cog")
    async def reload_autocomplete(self, interaction: discord.Interaction, current: str):
        # Evita erro caso alguém consiga burlar
        if not await interaction.client.is_owner(interaction.user):
            return []

        extensions = [ext.replace("cogs.", "") for ext in self.bot.extensions.keys()]

        # O Discord permite no máximo 25 escolhas no autocomplete
        choices = [app_commands.Choice(name="all", value="all")]
        for ext in extensions:
            if current.lower() in ext.lower():
                choices.append(app_commands.Choice(name=ext, value=ext))

        return choices[:25] # Retorna o limite seguro

    # Tratamento de erro se algum intrometido tentar usar o Slash /reload
    @reload.error
    async def reload_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(
                "💢 Tira as mãos daí! Só o meu criador pode mexer nas minhas configurações internas!",
                ephemeral=True
            )
        else:
            await interaction.response.send_message("❌ Ocorreu um erro ao processar o comando de desenvolvedor.", ephemeral=True)


    # ==========================================
    # 2. COMANDO POR PREFIXO (!reload)
    # ==========================================
    @commands.command(name="reload", hidden=True)
    @commands.is_owner()
    async def prefix_reload(self, ctx: commands.Context, cog: str = "all"):
        """Comando de emergência para recarregar módulos via chat."""
        async with ctx.typing():
            try:
                if cog.lower() == "all":
                    extensions = list(self.bot.extensions.keys())
                    for ext in extensions:
                        await self.bot.reload_extension(ext)
                    await ctx.reply(f"🔄 *Ufa...* Reiniciei todos os meus **{len(extensions)}** módulos por comando de voz. 💅")
                else:
                    cog_path = f"cogs.{cog}" if not cog.startswith("cogs.") else cog
                    await self.bot.reload_extension(cog_path)
                    await ctx.reply(f"✅ Módulo `{cog_path}` recarregado com sucesso. 🙄")
            except Exception as e:
                await ctx.reply(f"❌ Seu código quebrou, b-baka:\n```py\n{e}\n```")

    @prefix_reload.error
    async def prefix_reload_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.NotOwner):
            # Ignora silenciosamente
            pass

async def setup(bot: commands.Bot):
    await bot.add_cog(Developer(bot))
