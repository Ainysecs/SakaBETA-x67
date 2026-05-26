import discord
from discord.ext import commands
from discord import app_commands

class TesteCarregamento(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="testarsaka", description="Comando para testar se o Load Inteligente funcionou!")
    async def testarsaka(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            "✨ **Opa!** Se você está vendo isso, significa que o seu sistema de `reload` "
            "foi inteligente o suficiente para me carregar sozinho! Banzai! 🌸", 
            ephemeral=True
        )

async def setup(bot: commands.Bot):
    await bot.add_cog(TesteCarregamento(bot))