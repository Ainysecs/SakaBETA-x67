import io
import os
import logging
from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

# Importações do Hugging Face (huggingface_hub já instalado)
from huggingface_hub import AsyncInferenceClient
from huggingface_hub.utils import HfHubHTTPError

from ai_chat import ai_group

logger = logging.getLogger(__name__)

class ImageGeneration(commands.Cog):

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

        # PRO TIP: Inicializa o cliente ASSÍNCRONO do Hugging Face.
        # Defina a variável 'HF_TOKEN' no seu arquivo .env com o seu Write/Read Token do site.
        self.client = AsyncInferenceClient(token=os.environ.get("HF_TOKEN"))

        # PRO TIP: Deixamos o modelo dinâmico por string. Se você quiser testar outro modelo do HF
        # (como SDXL, Flux-Dev, etc), basta mudar no .env sem mexer no código.
        # O 'FLUX.1-schnell' é um dos melhores e mais rápidos atualmente na API gratuita deles.
        self.model_name = os.environ.get("HF_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell")

        canal_id = os.environ.get("AI_CHANNEL_ID")
        self._canal_permitido_id: Optional[int] = int(canal_id) if canal_id and canal_id.strip() else None

    def _verificar_canal(self, interaction: discord.Interaction) -> bool:
        if self._canal_permitido_id and interaction.channel_id != self._canal_permitido_id:
            return False
        return True

    @ai_group.command(name="draw", description="Faça a Saka gerar uma imagem para você usando IA.")
    @app_commands.describe(prompt="O que você deseja que seja desenhado? Seja descritivo!")
    @app_commands.guild_only()
    @app_commands.checks.cooldown(1, 30.0)
    async def draw_image(self, interaction: discord.Interaction, prompt: str) -> None:
        """Subcomando de Barra (/ai draw) para invocar o modelo do Hugging Face."""

        if not self._verificar_canal(interaction):
            await interaction.response.send_message(
                "A sua total falta de senso de direção me dá um nó na cabeça... Use o canal correto se quiser algo de mim! 🙄",
                ephemeral=True
            )
            return

        # Defer público (avisa que ela começou o processo)
        await interaction.response.defer(thinking=True, ephemeral=False)

        try:
            await interaction.edit_original_response(
                content=f"😤 O-Olha, eu só vou fazer isso porque não tenho nada melhor para fazer, ok?! "
                        f"Espera aí... *gerando '{prompt}'*"
            )

            # PRO TIP: Chamada assíncrona para a API do Hugging Face Serverless
            # text_to_image retorna um objeto PIL.Image
            image = await self.client.text_to_image(
                prompt=prompt,
                model=self.model_name
            )

            # PRO TIP: Como o HF retorna um objeto PIL Image, salvamos ele temporariamente
            # em um buffer de memória convertido para bytes em formato PNG.
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            buffer.seek(0) # Reseta o ponteiro para o início do arquivo em memória

            # Cria o arquivo do Discord pronto para envio
            discord_file = discord.File(fp=buffer, filename="saka_art.png")

            await interaction.followup.send(
                content=f"{interaction.user.mention} 💅 Prontinho. Nem comece a elogiar, eu sei que ficou perfeito!",
                file=discord_file
            )

        except HfHubHTTPError as hf_err:
            logger.error(f"Erro na API do Hugging Face (HTTP {hf_err.response.status_code}): {hf_err}")
            await interaction.followup.send(
                "❌ O servidor do Hugging Face está sobrecarregado ou o token falhou. Tente de novo depois.",
                ephemeral=True
            )
        except Exception as error:
            logger.error(f"Falha crítica na geração de imagem (/ai draw): {error}", exc_info=True)
            await interaction.followup.send(
                f"❌ Aconteceu uma pane no meu sistema de desenho: {error}",
                ephemeral=True
            )

    # === TRATAMENTO DE ERROS DO SUBCOMANDO ===
    @draw_image.error
    async def draw_image_error(self, interaction: discord.Interaction, error: app_commands.AppError) -> None:
        if isinstance(error, app_commands.CommandOnCooldown):
            minutos, segundos = divmod(int(error.retry_after), 60)
            tempo_formatado = f"{minutos}m {segundos}s" if minutos > 0 else f"{segundos}s"

            await interaction.response.send_message(
                f"Não me peça tantas coisas ao mesmo tempo! Espere **{tempo_formatado}** antes de me incomodar de novo. 😤",
                ephemeral=True
            )
        elif isinstance(error, app_commands.NoPrivateMessage):
            await interaction.response.send_message(
                "❌ Este comando só pode ser executado dentro de servidores.",
                ephemeral=True
            )
        else:
            logger.error(f"Erro não tratado no subcomando (/ai draw): {error}", exc_info=True)
            msg_erro = "❌ Um erro inesperado aconteceu internamente ao tentar desenhar."
            if interaction.response.is_done():
                await interaction.followup.send(msg_erro, ephemeral=True)
            else:
                await interaction.response.send_message(msg_erro, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ImageGeneration(bot))
