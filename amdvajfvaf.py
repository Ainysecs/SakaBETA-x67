import random
import logging
import discord
from discord.ext import commands
from discord import app_commands

logger = logging.getLogger('saka.cogs.meme')

class ModuloMeme(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(
        name="gado", 
        description="[MEME] Calcula o seu nível de gado (ou de um usuário alvo) com precisão científica."
    )
    @app_commands.describe(alvo="O usuário que você quer testar (opcional)")
    async def gado(self, ctx: commands.Context, alvo: discord.Member = None):
        # Se nenhum usuário for marcado, o alvo é quem mandou o comando
        usuario = alvo or ctx.author
        porcentagem = random.randint(0, 100)
        
        # Define a reação da Saka com base na porcentagem
        if porcentagem == 0:
            status = "🗿 **Inabalável.** Uma máquina fria e calculista. O último romântico morreu e você herdou o desinteresse."
        elif porcentagem <= 30:
            status = "🤨 **Baixo risco.** Você ainda mantém a dignidade, mas às vezes dá um deslize se a pessoa mandar um 'oi'."
        elif porcentagem <= 70:
            status = "🚨 **Alerta Vermelho.** Você já curte stories antigos e responde em menos de 2 segundos. Cuidado."
        elif porcentagem <= 99:
            status = "🐂 **Gado Master.** Você provavelmente aceitaria ser carregado no bolso, compra assinatura de canal privado e pede desculpas por respirar perto da pessoa."
        else:
            status = "👑 **REI DO GADO.** O próprio criador do pasto. Seu nome deveria ser um emoji de chifre. Não há mais salvação para você."

        msg = f"🐂 | **Medidor de Gado da Saka**\n**Usuário:** {usuario.mention}\n**Nível:** `{porcentagem}%`\n\n> {status}"

        # Usa o mesmo padrão de resposta segura contra oscilações que você tem no projeto
        if ctx.interaction:
            await ctx.interaction.response.send_message(msg, ephemeral=False)
        else:
            try:
                await ctx.reply(msg)
            except discord.HTTPException:
                await ctx.send(msg)

async def setup(bot: commands.Bot):
    await bot.add_cog(ModuloMeme(bot))

# o re-load, caso funcione, deverá carregar isso ao inves de dar erro
