import discord
from discord.ext import commands
from pathlib import Path
from collections import defaultdict

class CogsManager(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.cogs_dir = Path("cogs")

    # 1. Isso gera tanto o /cogs quanto o !cogs
    @commands.hybrid_command(name="cogs", description="Painel detalhado com o status de todos os módulos")
    # 2. checagem nativa do dpy para donos do bot
    @commands.is_owner()
    async def cogs(self, ctx: commands.Context) -> None:
        # 3. ctx.defer funciona tanto para slash quanto para prefixo
        await ctx.defer(ephemeral=True)

        if not self.cogs_dir.exists() or not self.cogs_dir.is_dir():
            await ctx.send(
                "I-Isso é uma piada?! O diretório `cogs` sumiu do mapa! Como eu deveria listar algo que você nem se deu ao trabalho de criar corretamente? Me poupe da sua incompetência! 💢😳",
                ephemeral=True
            )
            return

        carregados = set(self.bot.extensions.keys())
        categorias: dict[str, list[str]] = defaultdict(list)
        total_online = 0
        total_encontrados = 0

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
                valor_field = "\n".join(modulos)

                if len(valor_field) > 1024:
                    valor_field = valor_field[:1015] + "\n... (e tem mais coisa, mas cansei de listar)"

                embed.add_field(name=f"📁 {pasta}", value=valor_field, inline=False)

        embed.set_footer(text=f"Status: {total_online}/{total_encontrados} operantes. Satisfeito?")

        await ctx.send(
            content="Aqui está o relatório. Tente não quebrar nada enquanto eu não estiver olhando. 🙄✨",
            embed=embed,
            ephemeral=True
        )

    @cogs.error
    async def cogs_error(self, ctx: commands.Context, error: commands.CommandError):
        # A checagem is_owner lança um NotOwner se falhar
        if isinstance(error, commands.NotOwner):
            await ctx.send(
                "I-I-Ih! O que você está pensando?! Esse comando é estritamente confidencial para a liderança da SEO! Isso é inaceitável para uma dama do meu calibre!! 💢😳",
                ephemeral=True
            )

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(CogsManager(bot))
