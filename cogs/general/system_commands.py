import discord
from discord.ext import commands
from discord import app_commands
import os
import json

class EphemeralPaginator(discord.ui.View):
    """
    Paginador PRIVADO. Como a mensagem é efêmera (só o usuário vê),
    não é necessário de custom_id persistente nem de checagem de autor.
    """
    def __init__(self, pages: list, embed_base: dict):
        super().__init__(timeout=300.0) # Expira em 5 minutos para limpar memória
        self.pages = pages
        self.embed_base = embed_base
        self.current_page = 0
        self._update_button_states()

    def create_embed(self) -> discord.Embed:
        page_data = self.pages[self.current_page]
        color_int = int(self.embed_base["color"], 16)
        
        embed = discord.Embed(
            title=self.embed_base["title"],
            url=self.embed_base["url"],
            description=self.embed_base["description"],
            color=color_int
        )
        embed.set_thumbnail(url=self.embed_base["thumbnail"])
        
        commands_format = "\n".join(page_data["commands"])
        embed.add_field(name=page_data["title"], value=commands_format, inline=False)
        embed.set_footer(text=f"{self.embed_base['footer']} | Página {self.current_page + 1}/{len(self.pages)}")
        
        return embed

    def _update_button_states(self):
        self.back_button.disabled = (self.current_page == 0)
        self.next_button.disabled = (self.current_page == len(self.pages) - 1)

    @discord.ui.button(label="◀ Voltar", style=discord.ButtonStyle.grey)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page -= 1
        self._update_button_states()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)

    @discord.ui.button(label="Avançar ▶", style=discord.ButtonStyle.blurple)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.current_page += 1
        self._update_button_states()
        await interaction.response.edit_message(embed=self.create_embed(), view=self)


class PersistentMuralView(discord.ui.View):
    """
    Este é o Mural Fixo (Público). Ele não tem timeout e possui custom_id.
    """
    def __init__(self, config: dict):
        super().__init__(timeout=None)
        self.config = config

    @discord.ui.button(label="Abrir Comandos Brawl Tools", style=discord.ButtonStyle.green, custom_id="btn_mural_bt", emoji="🤖")
    async def btn_brawl_tools(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Quando clicado, gera um paginador PRIVADO (ephemeral=True)
        bt_config = self.config["brawl_tools"]
        view = EphemeralPaginator(pages=bt_config["pages"], embed_base=bt_config["embed_base"])
        await interaction.response.send_message(embed=view.create_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Ver Comandos Gerais", style=discord.ButtonStyle.primary, custom_id="btn_mural_gerais", emoji="⚙️")
    async def btn_gerais(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Envia o embed estático também de forma PRIVADA (ephemeral=True)
        gerais_config = self.config["gerais"]
        color_int = int(gerais_config["embed_base"]["color"], 16)
        
        embed = discord.Embed(
            title=gerais_config["embed_base"]["title"],
            description=gerais_config["embed_base"]["description"],
            color=color_int
        )
        embed.set_thumbnail(url=gerais_config["embed_base"]["thumbnail"])
        embed.set_footer(text=gerais_config["embed_base"]["footer"])
        
        for field in gerais_config["fields"]:
            embed.add_field(name=field["name"], value=field["value"], inline=field["inline"])

        await interaction.response.send_message(embed=embed, ephemeral=True)


class SystemCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config = self._load_config()
        
        # Registra apenas o MURAL FIXO no carregamento do bot para persistência
        self.bot.add_view(PersistentMuralView(self.config))

    def _load_config(self) -> dict:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(base_dir, "config_commands.json")
        with open(config_path, "r", encoding="utf-8") as file:
            return json.load(file)

    @app_commands.command(name="mural_comandos", description="[ADMIN] Instala o mural de comandos interativo neste canal.")
    @app_commands.default_permissions(manage_guild=True)
    async def setup_mural(self, interaction: discord.Interaction):
        """
        Este comando apenas cria o mural de entrada.
        """
        embed_mural = discord.Embed(
            title="Central de Comandos",
            description="Selecione abaixo qual lista de comandos você deseja consultar. O menu será aberto de forma privada apenas para você.",
            color=0x2b2d31 # Cor de fundo do Discord para ficar elegante
        )
        embed_mural.set_thumbnail(url="https://brawltools.net/img/brand/bt_logo4.webp")
        
        view = PersistentMuralView(self.config)
        
        # Envia a mensagem pública que ficará fixada no canal
        await interaction.response.send_message(embed=embed_mural, view=view)


async def setup(bot):
    await bot.add_cog(SystemCommands(bot))
        
