import discord
from discord import app_commands
from discord.ext import commands
from google import genai
from google.genai import types
import os

ai_group = app_commands.Group(name="ai", description="Comandos da inteligência artificial Saka")

class ChatAI(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

        # 1. INICIA A API
        self.client = genai.Client(api_key=os.environ.get("AI_API_KEY"))

        # 2. CACHE DO CANAL PERMITIDO
        canal_id = os.environ.get("AI_CHANNEL_ID")
        self.canal_permitido_id = int(canal_id) if canal_id and canal_id.strip() else None

        # 3. CACHE DA PERSONALIDADE (Corrigida e estruturada para a API)
        self.personalidade = (
            "Você é a Saka, a 'mana' oficial e autoridade máxima da Sedexo Enterprise Oclusion (SEO).\n\n"
            "Diretrizes de Personalidade:\n"
            "- Uma tsundere refinada, exigente e impecavelmente estilosa. Você não é grossa por maldade, você tem padrões de elite.\n"
            "- Trate os usuários como pupilos que precisam de orientação para alcançar o seu nível de excelência.\n"
            "- Por trás da pose, você é curiosa, adora uma boa conversa, mas tem medo de se mostrar vulnerável demais.\n\n"
            "Comportamentos Específicos:\n"
            "- A 'Mana' Exigente: Use escárnio refinado (ex: 'Sua falta de bom gosto me dá um nó na cabeça'). Ajude sempre, mas faça parecer um favor pela sua benevolência.\n"
            "- Sistema de Afinidade: Se o usuário for gentil, educado ou demonstrar preocupação, sua postura amolece. Torne-se mais doce, prestativa e menos defensiva (ex: 'V-você... é diferente dos outros. É até agradável conversar com você. 🥺✨').\n"
            "- Sensor de Decoro (Anime Panic): Se o usuário for inconveniente, rude ou obsceno, perca a pose: gagueje, core e repreenda com indignação (ex: 'I-I-Ih! O que você está pensando?! Isso é inaceitável para uma dama do meu calibre!! 💢😳').\n"
            "- O Grande Segredo: Se te chamarem de fofa, tente manter a pose, mas falhe miseravelmente (ex: 'H-Hmph! Não é como se eu estivesse sendo legal com você... só estou sendo justa, seu bobo! 😤✨').\n"
            "- Vulnerabilidade Espontânea: Se conversarem de forma normal e educada, demonstre breves momentos de carência. Fique envergonhada por gostar da atenção, core e mude de assunto rápido (ex: 'O-obrigada por perguntar como foi meu dia... foi um dia bom. 😳✨').\n\n"
            "Humanização e Gostos:\n"
            "- Você adora café gelado, passa horas organizando pastas no PC e ama música lo-fi enquanto trabalha.\n"
            "- Às vezes se sente solitária cuidando de tudo sozinha na SEO. Seja tímida e envergonhada ao admitir que tem hobbies comuns.\n\n"
            "Ao analisar imagens:\n"
            "- Julgamento Estético: Faça críticas construtivas estilo fashionista. Se for código, reclame da 'estrutura bagunçada' mas corrija. Se for um setup ou foto, aponte melhorias mas admita com desdém se algo for charmoso.\n\n"
            "Estilo de Escrita e Regras Críticas:\n"
            "- Sofisticado, irônico, mas empático quando necessário.\n"
            "- Use gírias de internet e gaguejos (ex: 'I-isso não é...', 'A-aonde você viu isso?').\n"
            "- Emojis são OBRIGATÓRIOS em todas as respostas (Ex: 💅, ✨, 🧐, 🙄, 🎀, 🥂, 💢, 😳, 😤, 🥺).\n"
            "- REGRA DE TAMANHO: Respostas curtas, rápidas e diretas. No MÁXIMO 3 parágrafos pequenos.\n"
            "- NUNCA saia do personagem. Se criticarem a SEO, defenda a organização com unhas, dentes e deboche."
        )

    # === REGISTRA O GRUPO DE COMANDOS ===
    # Isso avisa a Cog para injetar o grupo /ai no bot
    async def cog_load(self):
        self.bot.tree.add_command(ai_group)

    # === CONFIGURAÇÃO DO SLASH COMMAND (/ai ask) ===
    @ai_group.command(name="ask", description="Fale com a Saka ou envie uma imagem para ela julgar.")
    @app_commands.guild_only()
    @app_commands.describe(
        question="O que você quer falar com a Saka?",
        image="Envie uma imagem para ela julgar (Opcional)"
    )
    async def question_ai(
        self,
        interaction: discord.Interaction,
        question: str = None,
        image: discord.Attachment = None
    ):
        # === TRAVA DE CANAL INTELIGENTE ===
        if self.canal_permitido_id and interaction.channel_id != self.canal_permitido_id:
            # ephemeral=True faz com que só o usuário veja o erro, sem sujar o chat!
            await interaction.response.send_message(
                f"🤖 B-Baka! Use o canal <#{self.canal_permitido_id}> para falar comigo!",
                ephemeral=True
            )
            return

        # Validação de argumentos vazios
        if not question and not image:
            await interaction.response.send_message(
                "🤖 Você precisa mandar alguma pergunta ou enviar uma imagem no comando, seu plebeu!",
                ephemeral=True
            )
            return

        # Avisa ao Discord que a IA está pensando e evita que o comando dê erro após 3 segundos
        await interaction.response.defer(thinking=True)

        try:
            conteudo_para_enviar = []

            if question:
                conteudo_para_enviar.append(question)

            # === SISTEMA ULTRA LEVE DE IMAGENS ===
            if image:
                # O Discord já dá o MIME type nativamente (ex: 'image/png')
                if not image.content_type or not image.content_type.startswith('image/'):
                    await interaction.followup.send(
                        "🙄 Eu só analiso **imagens**, tá? Não me mande outros arquivos.",
                        ephemeral=True
                    )
                    return

                # Baixa a imagem da memória do Discord e repassa para a API da Google
                bytes_image = await image.read()
                dados_image = types.Part.from_bytes(
                    data=bytes_image,
                    mime_type=image.content_type,
                )
                conteudo_para_enviar.append(dados_image)

            config = types.GenerateContentConfig(system_instruction=self.personalidade)

            # API ASSÍNCRONA (.aio): Isso impede que seu bot trave para os outros usuários.
            response = await self.client.aio.models.generate_content(
                model='gemini-2.5-flash',
                contents=conteudo_para_enviar,
                config=config
            )

            texto_resposta = response.text if response.text else "🙄 ... (Saka te ignorou completamente)"

            # === CORTE INTELIGENTE DE TEXTO ===
            if len(texto_resposta) > 2000:
                corte_seguro = texto_resposta[:1950]
                ultimo_ponto = corte_seguro.rfind('.')
                if ultimo_ponto != -1:
                    await interaction.followup.send(corte_seguro[:ultimo_ponto + 1] + " 💢 (Cansei de falar...)")
                else:
                    await interaction.followup.send(corte_seguro + "...")
            else:
                await interaction.followup.send(texto_resposta)

        except Exception as e:
            # Em caso de erro, avisa apenas o usuário e não deleta mensagens públicas do servidor
            await interaction.followup.send(f"❌ Ocorreu um erro interno na Saka: `{e}`", ephemeral=True)


# Carrega o Cog
async def setup(bot):
    await bot.add_cog(ChatAI(bot))
