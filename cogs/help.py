import discord
from discord.ext import commands
from discord import app_commands

class HelpDropdown(discord.ui.Select):
    def __init__(self, config_help: dict, bot_user: discord.ClientUser):
        self.config_help = config_help
        self.categorias = config_help["categorias"]
        self.bot_user = bot_user
        
        options = []
        for key, dados in self.categorias.items():
            nome_completo = dados["nome"]
            # Extrai o emoji (primeiro caractere) e o texto para a UI do Discord
            emoji = nome_completo.split()[0] if " " in nome_completo else None
            label = nome_completo.replace(emoji, "").strip() if emoji else nome_completo
            
            options.append(discord.SelectOption(
                label=label, 
                value=key, # Passamos a chave (ex: 'admin') como valor oculto
                emoji=emoji, 
                description=f"Ver comandos de {label}"
            ))

        super().__init__(
            placeholder="Selecione uma categoria de comandos...",
            min_values=1,
            max_values=1,
            options=options
        )

    async def callback(self, interaction: discord.Interaction):
        categoria_key = self.values[0]
        dados_cat = self.categorias[categoria_key]
        msgs = self.config_help["messages"]
        
        embed = discord.Embed(
            title=dados_cat["nome"],
            description=f"{dados_cat['descricao']}\n\n{msgs['hybrid_note']}",
            color=discord.Color.blurple()
        )
        
        linhas = [f"**{item['cmd']}** - {item['desc']}" for item in dados_cat["comandos"]]
        embed.add_field(name="Comandos Disponíveis", value="\n".join(linhas), inline=False)
        
        icone_bot = self.bot_user.display_avatar.url if self.bot_user.display_avatar else None
        embed.set_footer(text=msgs["footer"], icon_url=icone_bot)

        # Atualiza a mensagem na mesma janela
        await interaction.response.edit_message(embed=embed)


class HelpView(discord.ui.View):
    def __init__(self, config_help: dict, bot_user: discord.ClientUser):
        super().__init__(timeout=120)
        self.add_item(HelpDropdown(config_help, bot_user))


class HelpCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        # Remove o comando 'help' nativo do discord.py para injetar o nosso
        self.bot.remove_command("help")

    def _gerar_embed_categoria(self, config_help: dict, categoria_key: str) -> discord.Embed:
        """Gera o embed direto para uma categoria específica."""
        dados_cat = config_help["categorias"][categoria_key]
        msgs = config_help["messages"]
        
        embed = discord.Embed(
            title=dados_cat["nome"],
            description=f"{dados_cat['descricao']}\n\n{msgs['hybrid_note']}",
            color=discord.Color.blurple()
        )
        linhas = [f"**{item['cmd']}** - {item['desc']}" for item in dados_cat["comandos"]]
        embed.add_field(name="Comandos Disponíveis", value="\n".join(linhas), inline=False)
        
        icone_bot = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
        embed.set_footer(text=msgs["footer"], icon_url=icone_bot)
        return embed

    @commands.hybrid_command(name="help", description="Mostra o painel interativo de comandos da Saka.", aliases=["ajuda"])
    @app_commands.describe(categoria="Deseja ir direto para uma categoria específica?")
    @app_commands.choices(categoria=[
        app_commands.Choice(name="⚙️ Administração", value="admin"),
        app_commands.Choice(name="🛡️ Moderação", value="mod"),
        app_commands.Choice(name="🧩 Extras & Utilidades", value="utils"),
        app_commands.Choice(name="🌐 Área Pública", value="public"),
    ])
    async def help_command(self, ctx: commands.Context, categoria: str = None):
        # Acessa o JSON centralizado no bot
        # Adapte 'locales_pt_br_help' para a variável exata que você usa no seu main.py
        config_help = self.bot.config.locales_pt_br_help
        msgs = config_help["messages"]

        # Se o usuário pediu uma categoria específica direto no comando (ex: /help categoria:admin ou !help admin)
        if categoria:
            categoria_key = categoria.lower()
            if categoria_key in config_help["categorias"]:
                embed = self._gerar_embed_categoria(config_help, categoria_key)
                # Envia efêmero no Slash, público com autodestruição no Legacy
                if ctx.interaction:
                    await ctx.send(embed=embed, ephemeral=True)
                else:
                    await ctx.send(embed=embed, delete_after=120)
                    try: await ctx.message.delete()
                    except: pass
                return
            else:
                erro_msg = msgs["invalid_category"].replace("{cat}", categoria)
                await ctx.send(erro_msg, ephemeral=True, delete_after=10)
                return

        # Se não escolheu categoria, abre o menu interativo padrão
        embed_inicial = discord.Embed(
            title=msgs["main_title"],
            description=msgs["main_description"],
            color=discord.Color.blurple()
        )
        icone_bot = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
        embed_inicial.set_thumbnail(url=icone_bot)

        view = HelpView(config_help, self.bot.user)

        if ctx.interaction:
            await ctx.send(embed=embed_inicial, view=view, ephemeral=True)
        else:
            await ctx.send(embed=embed_inicial, view=view, delete_after=120)
            try:
                await ctx.message.delete()
            except discord.Forbidden:
                pass

async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))