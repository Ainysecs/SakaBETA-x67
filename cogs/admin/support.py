import os
import discord
import logging
from discord.ext import commands
from discord import app_commands, ui

logger = logging.getLogger('saka.cogs.support')

class ViewSAC(ui.View):
    def __init__(self):
        # timeout=None é obrigatório para persistência
        super().__init__(timeout=None)

    @ui.button(label="Falar com Suporte", style=discord.ButtonStyle.green, custom_id="sac_atendente_btn_v1")
    async def confirm(self, interaction: discord.Interaction, button: ui.Button):
        logger.info(f"🎫 {interaction.user} (ID: {interaction.user.id}) clicou em Falar com Suporte.")
        text = "Parabéns, você ativou o meu protocolo de atendimento. Agora, faça o favor de esperar sentadinho. Se clicar de novo, só vai provar o quão desesperado você está... e a minha benevolência tem limites, ouviu? ✨"
        await interaction.response.send_message(content=text, ephemeral=True)

    @ui.button(label="Desistir", style=discord.ButtonStyle.danger, custom_id="sac_desistir_btn_v1")
    async def cancel(self, interaction: discord.Interaction, button: ui.Button):
        logger.info(f"💅 {interaction.user} (ID: {interaction.user.id}) desistiu do suporte.")
        msg = "Processo encerrado! Minha nossa, que alívio... Saka agradece imensamente por você ter desistido e poupado a minha beleza desse estresse. Não volte, a menos que aprenda a ter bom gosto. 💅✨"
        await interaction.response.send_message(content=msg, ephemeral=True)


class Support(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_load(self):
        # Registra a View globalmente para manter a persistência após reinicializações
        self.bot.add_view(ViewSAC())
        logger.info("✅ View persistente 'ViewSAC' registrada com sucesso.")

    @app_commands.command(name="support", description="Inicia o painel de suporte do Saka")
    async def support(self, interaction: discord.Interaction):
        # 1. Validação de Dono (Owner Only)
        if not await self.bot.is_owner(interaction.user):
            await interaction.response.send_message(
                "❌ I-I-Ih! O que você pensa que está fazendo?! Só o meu mestre tem autoridade para me invocar assim. Um mero mortal como você não dita as ordens por aqui, então trate de recolher a sua audácia! 💢😳",
                ephemeral=True
            )
            return

        # 2. Conversão segura do ID do canal
        try:
            canal_id = int(os.getenv('SUPPORT_CHANNEL_ID', '0'))
        except ValueError:
            logger.error("❌ A variável 'SUPPORT_CHANNEL_ID' no .env não é um número válido.")
            canal_id = 0

        # 3. Verificação de canal (se configurado)
        if canal_id and interaction.channel.id != canal_id:
            await interaction.response.send_message(f"❌ Olha o tamanho desse servidor e você me chama justamente aqui? Vá para <#{canal_id}> antes que eu perca a pouca paciência que me resta. 🙄", ephemeral=True)
            return

        # 4. Envio do Painel
        embed = discord.Embed(
            title="🎯 Saka - Sistema de Suporte",
            description="Clique no botão abaixo para ser mal atendido:",
            color=discord.Color.blue()
        )

        await interaction.response.send_message(embed=embed, view=ViewSAC())
        logger.info(f"📢 Painel de suporte criado por {interaction.user} em {interaction.guild.name}")


async def setup(bot: commands.Bot):
    await bot.add_cog(Support(bot))
