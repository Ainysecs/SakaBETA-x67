import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os

class ChatAI(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        
        # INICIA A API
        self.client = genai.Client(api_key=os.getenv("AI_API_KEY"))

        # CACHE DO CANAL PERMITIDO
        canal_id = os.getenv("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

    @app_commands.command(name="ai", description="Fale com a Saka ou envie uma imagem para ela julgar.")
    @app_commands.guild_only()
    @app_commands.describe(
        question="O que você quer falar com a Saka?",
        image="Envie uma imagem para ela julgar (Opcional)"
    )
    @app_commands.checks.cooldown(1, 60.0, key=lambda i: i.user.id)
    async def question_ai(
        self,
        interaction: discord.Interaction,
        question: str = None,
        image: discord.Attachment = None
    ):
        # Acessando a estrutura exata: config/locales/pt_br/ai
        # (Adapte os nomes abaixo caso seu loader no main.py use um padrão de nomenclatura diferente)
        config_ai = self.bot.config.locales_pt_br_ai_config
        msgs = config_ai["messages"]
        limits = config_ai["limits"]
        personalidade = self.bot.config.locales_pt_br_ai_persona

        # === 1. VALIDAÇÕES PRÉ-DEFER ===
        if self.canal_permitido_id and interaction.channel_id != self.canal_permitido_id:
            msg_canal = msgs["wrong_channel"].replace("{channel_id}", str(self.canal_permitido_id))
            await interaction.response.send_message(msg_canal, ephemeral=True)
            return

        if not question and not image:
            await interaction.response.send_message(msgs["empty_prompt"], ephemeral=True)
            return

        if image:
            is_valid_type = image.content_type and image.content_type.startswith('image/')
            is_valid_size = image.size <= limits["max_image_size_bytes"]
            
            if not is_valid_type or not is_valid_size:
                await interaction.response.send_message(msgs["invalid_image"], ephemeral=True)
                return

        # === 2. DEFER ===
        await interaction.response.defer(thinking=True)

        # === 3. PROCESSAMENTO API ===
        try:
            conteudo_para_enviar = []

            if question:
                conteudo_para_enviar.append(question)

            if image:
                bytes_image = await image.read()
                dados_image = types.Part.from_bytes(
                    data=bytes_image,
                    mime_type=image.content_type,
                )
                conteudo_para_enviar.append(dados_image)

            api_config = types.GenerateContentConfig(system_instruction=personalidade)

            response = await self.client.aio.models.generate_content(
                model='gemini-2.5-flash',
                contents=conteudo_para_enviar,
                config=api_config
            )

            texto_resposta = response.text if response.text else msgs["ignored"]

            # === 4. ENVIO ===
            if len(texto_resposta) > 2000:
                corte_seguro = texto_resposta[:1950]
                ultimo_ponto = corte_seguro.rfind('.')
                if ultimo_ponto != -1:
                    await interaction.followup.send(corte_seguro[:ultimo_ponto + 1] + msgs["cut_suffix"])
                else:
                    await interaction.followup.send(corte_seguro + "...")
            else:
                await interaction.followup.send(texto_resposta)

        except Exception as e:
            erro_msg = msgs["internal_error"].replace("{error}", str(e))
            await interaction.followup.send(erro_msg, ephemeral=True)

    @question_ai.error
    async def ai_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CommandOnCooldown):
            config_ai = self.bot.config.locales_pt_br_ai_config
            msg = config_ai["messages"]["cooldown"].replace("{retry_after}", f"{error.retry_after:.1f}")
            await interaction.response.send_message(msg, ephemeral=True)

async def setup(bot):
    await bot.add_cog(ChatAI(bot))