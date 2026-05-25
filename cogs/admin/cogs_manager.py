import logging
import discord
from discord.ext import commands
from pathlib import Path
from collections import defaultdict

# Configuração de um logger profissional para este arquivo
logger = logging.getLogger(__name__)

class CogsManager(commands.Cog):
    """
    Módulo de gerenciamento e monitoramento das extensões (Cogs) do bot.
    """
    
    # Constantes do Discord API
    MAX_EMBED_FIELD_LENGTH = 1024

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.cogs_dir = Path("cogs")

    @commands.hybrid_command(name="cogs", description="Painel detalhado com o status de todos os módulos")
    @commands.is_owner()
    async def cogs(self, ctx: commands.Context) -> None:
        # ctx.defer garante que o bot não dê "Interação Falhou" se a checagem de arquivos demorar
        await ctx.defer(ephemeral=True)

        if not self.cogs_dir.exists() or not self.cogs_dir.is_dir():
            logger.warning("O diretório 'cogs' não foi encontrado durante a execução do comando /cogs.")
            await ctx.send(
                "I-Isso é uma piada?! O diretório `cogs` sumiu do mapa! Como eu deveria listar algo que você nem se deu ao trabalho de criar corretamente? Me poupe da sua incompetência! 💢😳",
                ephemeral=True
            )
            return

        carregados = set(self.bot.extensions.keys())
        categorias: dict[str, list[str]] = defaultdict(list)
        total_online = 0
        total_encontrados = 0

        # Mapeando os arquivos iterativamente
        for path in self.cogs_dir.rglob("*.py"):
            if path.name == "__init__.py":
                continue

            modulo = ".".join(path.with_suffix("").parts)
            nome_pasta = path.parent.name.capitalize() if path.parent != self.cogs_dir else "Raiz"

            total_encontrados += 1
            if modulo in carregados:
                categorias[nome_pasta].append(f"🟢 `{modulo}`")
                total_online += 1
            else:
                categorias[nome_pasta].append(f"🔴 `{modulo}`")

        embed = discord.Embed(
            title="⚙️ Painel de Módulos (Cogs)",
            color=discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )

        if not categorias:
            embed.description = "Hmph! Não tem absolutamente nada aqui. Você esqueceu de colocar os módulos ou só está tentando perder meu tempo? 💢"
        else:
            for pasta, modulos in categorias.items():
                valor_field = ""
                mensagem_corte = "\n*... (e tem mais coisa, mas cansei de listar)*"
                
                # Montagem segura do texto para evitar quebrar a formatação do Markdown (crases)
                for mod in modulos:
                    # Verifica se a adição do próximo módulo ultrapassa o limite da API do Discord
                    if len(valor_field) + len(mod) + len(mensagem_corte) + 1 > self.MAX_EMBED_FIELD_LENGTH:
                        valor_field += mensagem_corte
                        break
                    valor_field += f"{mod}\n"

                embed.add_field(name=f"📁 {pasta}", value=valor_field.strip(), inline=False)

        embed.set_footer(text=f"Status: {total_online}/{total_encontrados} operantes. Satisfeito?")

        await ctx.send(
            content="Aqui está o relatório. Tente não quebrar nada enquanto eu não estiver olhando. 🙄✨",
            embed=embed,
            ephemeral=True
        )

    @cogs.error
    async def cogs_error(self, ctx: commands.Context, error: commands.CommandError) -> None:
        """Trata os erros especificamente lançados no comando de cogs."""
        if isinstance(error, commands.NotOwner):
            await ctx.send(
                "I-I-Ih! O que você está pensando?! Esse comando é estritamente confidencial para a liderança da SEO! Isso é inaceitável para uma dama do meu calibre!! 💢😳",
                ephemeral=True
            )
        else:
            # Para outros erros (como falta de permissão do próprio bot, timeout, etc)
            logger.error(f"Erro inesperado no comando /cogs disparado por {ctx.author}: {error}", exc_info=True)
            
            # Se a interação já foi "deferred", usar followup é mais seguro.
            if ctx.interaction and ctx.interaction.response.is_done():
                await ctx.interaction.followup.send("Hmph! Um erro interno bizarro aconteceu. Olhe o terminal.", ephemeral=True)
            else:
                await ctx.send("Hmph! Um erro interno bizarro aconteceu. Olhe o terminal.", ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(CogsManager(bot))