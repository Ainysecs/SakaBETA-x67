import discord
from discord import app_commands
from discord.ext import commands
from pathlib import Path
from collections import defaultdict

# Esta função serve como o "check" para os Slash Commands.
# Ela garante que apenas o dono da aplicação (eu) consiga executar o comando.
async def is_bot_owner(interaction: discord.Interaction) -> bool:
    return await interaction.client.is_owner(interaction.user)

class CogsManager(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.cogs_dir = Path("cogs")

    @app_commands.command(name="cogs", description="Painel detalhado com o status de todos os módulos")
    @app_commands.check(is_bot_owner)  # Agora sim ela existe! 💅
    async def cogs(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)

        # 1. Prevenção de erro: verifica se a pasta existe
        if not self.cogs_dir.exists() or not self.cogs_dir.is_dir():
            await interaction.followup.send(
                "I-Isso é uma piada?! O diretório `cogs` sumiu do mapa! Como eu deveria listar algo que você nem se deu ao trabalho de criar corretamente? Me poupe da sua incompetência! 💢😳",
                ephemeral=True
            )
            return

        # 2. Performance: Transforma as keys num set() para buscas O(1)
        carregados = set(self.bot.extensions.keys())

        # 3. Organização: defaultdict cria listas automaticamente para agrupar cogs por pasta
        categorias: dict[str, list[str]] = defaultdict(list)
        total_online = 0
        total_encontrados = 0

        # 4. Magia do Pathlib: rglob("*.py") acha todos os arquivos, inclusive em subpastas
        for path in self.cogs_dir.rglob("*.py"):
            if path.name == "__init__.py":
                continue

            # Converte o caminho do arquivo no formato de importação do Python (ex: cogs.admin.cogs_manager)
            modulo = ".".join(path.with_suffix("").parts)

            # Pega o nome da pasta pai para usar como categoria (Ex: "Admin", "General")
            nome_pasta = path.parent.name.capitalize() if path.parent != self.cogs_dir else "Raiz"

            total_encontrados += 1
            if modulo in carregados:
                categorias[nome_pasta].append(f"🟢 `{modulo}`")
                total_online += 1
            else:
                categorias[nome_pasta].append(f"🔴 `{modulo}`")

        # 5. UI
        embed = discord.Embed(
            title="⚙️ Painel de Módulos (Cogs)",
            color=discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )

        if not categorias:
            embed.description = "Hmph! Não tem absolutamente nada aqui. Você esqueceu de colocar os módulos ou só está tentando perder meu tempo? 💢"
        else:
            # Transforma as categorias em Fields separados no Embed
            for pasta, modulos in categorias.items():
                valor_field = "\n".join(modulos)

                # Proteção contra o limite do Discord (1024 chars por field)
                if len(valor_field) > 1024:
                    valor_field = valor_field[:1015] + "\n... (e tem mais coisa, mas cansei de listar)"

                embed.add_field(name=f"📁 {pasta}", value=valor_field, inline=False)

        # 6. Rodapé estatístico
        embed.set_footer(text=f"Status: {total_online}/{total_encontrados} operantes. Satisfeito?")

        await interaction.followup.send(
            content="Aqui está o relatório. Tente não quebrar nada enquanto eu não estiver olhando. 🙄✨",
            embed=embed
        )

    # Tratamento de erro caso um plebeu tente usar o comando de Admin
    @cogs.error
    async def cogs_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(
                "I-I-Ih! O que você está pensando?! Esse comando é estritamente confidencial para a liderança da SEO! Isso é inaceitável para uma dama do meu calibre!! 💢😳",
                ephemeral=True
            )

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(CogsManager(bot))
