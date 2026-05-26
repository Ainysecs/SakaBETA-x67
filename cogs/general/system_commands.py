import discord
from discord.ext import commands
from discord import app_commands
import os
import json

class CommandPaginator(discord.ui.View):
    """Paginador interativo para embeds longos (Opção A)."""
    def __init__(self, pages: list, embed_base: dict, author_id: int):
        super().__init__(timeout=60.0)
        self.pages = pages
        self.embed_base = embed_base
        self.author_id = author_id
        self.current_page = 0
        self.total_pages = len(pages)
        self.message = None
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
        embed.set_footer(text=f"{self.embed_base['footer']} | Página {self.current_page + 1}/{self.total_pages}")
        
        return embed

    def _update_button_states(self):
        self.back_button.disabled = (self.current_page == 0)
        self.next_button.disabled = (self.current_page == self.total_pages - 1)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.author_id:
            await interaction.response.send_message("❌ Apenas quem chamou o comando pode navegar nas páginas.", ephemeral=True)
            return False
        return True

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

    async def on_timeout(self):
        if self.message:
            for child in self.children:
                child.disabled = True
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


class SystemCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.config = self._load_config()

    def _load_config(self) -> dict:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(base_dir, "config_commands.json")
        with open(config_path, "r", encoding="utf-8") as file:
            return json.load(file)

    # Criação do Slash Command com a tipagem de escolhas
    @app_commands.command(name="comandos", description="Consulta os comandos úteis do servidor ou do Brawl Tools.")
    @app_commands.choices(categoria=[
        app_commands.Choice(name="Brawl Tools (Páginas)", value="brawl_tools"),
        app_commands.Choice(name="Gerais do Servidor", value="gerais")
    ])
    async def comandos_slash(self, interaction: discord.Interaction, categoria: app_commands.Choice[str]):
        # === VALIDAÇÃO UNIVERSAL DE CARGO ===
        id_cargo_env = os.getenv('ROLE_ID')
        tem_permissao = False
        
        # Como estamos num Interaction, checamos os roles do usuário de forma um pouco diferente
        if id_cargo_env and isinstance(interaction.user, discord.Member):
            tem_permissao = any(role.id == int(id_cargo_env) for role in interaction.user.roles)

        if not tem_permissao:
            # Envia erro como "ephemeral" (apenas o infrator vê) e a mensagem se auto-destrói virtualmente.
            await interaction.response.send_message(self.config["messages"]["no_permission"], ephemeral=True)
            return

        # === OPÇÃO A: BRAWL TOOLS (Paginado) ===
        if categoria.value == "brawl_tools":
            bt_config = self.config["brawl_tools"]
            view = CommandPaginator(
                pages=bt_config["pages"],
                embed_base=bt_config["embed_base"],
                author_id=interaction.user.id
            )
            initial_embed = view.create_embed()
            
            # Envia a resposta inicial e salva no view para o timeout
            await interaction.response.send_message(embed=initial_embed, view=view)
            view.message = await interaction.original_response()

        # === OPÇÃO B: GERAIS (Estático) ===
        elif categoria.value == "gerais":
            gerais_config = self.config["gerais"]
            color_int = int(gerais_config["embed_base"]["color"], 16)
            
            embed = discord.Embed(
                title=gerais_config["embed_base"]["title"],
                description=gerais_config["embed_base"]["description"],
                color=color_int
            )
            embed.set_thumbnail(url=gerais_config["embed_base"]["thumbnail"])
            embed.set_footer(text=gerais_config["embed_base"]["footer"])
            
            # Adiciona os campos dinamicamente direto do JSON
            for field in gerais_config["fields"]:
                embed.add_field(name=field["name"], value=field["value"], inline=field["inline"])

            # Como é estático, não enviamos a 'view'
            await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(SystemCommands(bot))
        
