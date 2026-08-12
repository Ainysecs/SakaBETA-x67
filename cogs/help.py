import discord
from discord import app_commands
from discord.ext import commands
import logging
import traceback

logger = logging.getLogger(__name__)

DEFAULT_HELP_LOCALE = {
    "categorias": {},
    "messages": {
        "main_title": "Central de Ajuda",
        "main_description": "Use o menu abaixo para navegar pelos comandos.",
        "footer": "Sistema de Ajuda",
        "invalid_category": "Categoria '{cat}' não encontrada.",
        "dropdown_placeholder": "Selecione uma categoria...",
        "no_commands": "Nenhum comando nesta categoria.",
        "category_not_found": "Categoria Desconhecida",
    },
}

GITHUB_REPO_URL = "https://github.com/Ainysecs/SakaBOT"
INLINE_SPLIT_THRESHOLD = 6

# ------------------------------------------------------------
# Dropdown com autocomplete
# ------------------------------------------------------------
class HelpDropdown(discord.ui.Select):
    def __init__(self, locale: dict, bot_user: discord.ClientUser):
        self.locale = locale
        self.categorias = locale.get("categorias", {})
        self.bot_user = bot_user
        msgs = locale.get("messages", {})

        options = []
        for key, dados in self.categorias.items():
            if not isinstance(dados, dict):
                continue
            nome_completo = dados.get("nome", key)
            parts = nome_completo.split(maxsplit=1)
            emoji = parts[0] if len(parts) > 1 and not parts[0].isascii() else None
            label = parts[1] if emoji and len(parts) > 1 else nome_completo
            label = label[:100]

            options.append(
                discord.SelectOption(
                    label=label,
                    value=key,
                    emoji=emoji,
                    description=f"Ver comandos de {label}"[:100],
                )
            )

        placeholder = msgs.get("dropdown_placeholder", "Selecione uma categoria...")[:100]
        super().__init__(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
            options=options[:25],
        )

    async def callback(self, interaction: discord.Interaction):
        categoria_key = self.values[0]
        msgs = self.locale.get("messages", {})
        dados_cat = self.categorias.get(categoria_key, {})
        embed = self._build_category_embed(categoria_key, dados_cat, msgs)

        view: HelpView = self.view
        if view and hasattr(view, "back_button"):
            view.back_button.disabled = False

        await interaction.response.edit_message(embed=embed, view=view)

    def _build_category_embed(self, key: str, dados_cat: dict, msgs: dict) -> discord.Embed:
        """Monta o embed de uma categoria, com suporte a subcomandos, emoji e campos inline."""
        nome_cat = dados_cat.get("nome", key)
        desc_cat = dados_cat.get("descricao", "")
        embed = discord.Embed(
            title=nome_cat,
            description=desc_cat,
            color=discord.Color.blurple(),
        )

        comandos_raw = dados_cat.get("comandos", [])
        if not isinstance(comandos_raw, list):
            comandos_raw = []

        linhas_formatadas = []
        for item in comandos_raw:
            if not isinstance(item, dict):
                continue
            emoji_cmd = item.get("emoji", "")
            prefixo = f"{emoji_cmd} " if emoji_cmd else ""
            cmd_principal = item.get("cmd", "?")
            desc_principal = item.get("desc", "Sem descrição")
            linha = f"{prefixo}**{cmd_principal}** - {desc_principal}"
            linhas_formatadas.append(linha)

            subcomandos = item.get("subcomandos", [])
            if isinstance(subcomandos, list) and subcomandos:
                for sub in subcomandos:
                    if not isinstance(sub, dict):
                        continue
                    sub_emoji = sub.get("emoji", "")
                    sub_prefixo = f"{sub_emoji} " if sub_emoji else ""
                    sub_cmd = sub.get("cmd", "?")
                    sub_desc = sub.get("desc", "")
                    linha_sub = f"⠀└ {sub_prefixo}**{sub_cmd}** - {sub_desc}"
                    linhas_formatadas.append(linha_sub)

        if not linhas_formatadas:
            embed.add_field(
                name="Comandos",
                value=msgs.get("no_commands", "Nenhum comando."),
                inline=False,
            )
        elif len(linhas_formatadas) > INLINE_SPLIT_THRESHOLD:
            metade = len(linhas_formatadas) // 2 + (len(linhas_formatadas) % 2)
            col1 = "\n".join(linhas_formatadas[:metade])
            col2 = "\n".join(linhas_formatadas[metade:])
            embed.add_field(name="Comandos (1)", value=col1[:1024], inline=True)
            embed.add_field(name="Comandos (2)", value=col2[:1024], inline=True)
        else:
            embed.add_field(
                name="Comandos",
                value="\n".join(linhas_formatadas)[:1024],
                inline=False,
            )

        icon_url = self.bot_user.display_avatar.url if self.bot_user.display_avatar else None
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icon_url)
        return embed


# ------------------------------------------------------------
# View com botões e dropdown
# ------------------------------------------------------------
class HelpView(discord.ui.View):
    def __init__(self, locale: dict, bot_user: discord.ClientUser):
        super().__init__(timeout=300)
        self.locale = locale
        self.bot_user = bot_user
        self.msgs = locale.get("messages", {})

        categorias = locale.get("categorias", {})
        if isinstance(categorias, dict) and categorias:  
            self.dropdown = HelpDropdown(locale, bot_user)
            self.add_item(self.dropdown)

        self.back_button = discord.ui.Button(
            style=discord.ButtonStyle.secondary,
            label="Voltar",
            emoji="⬅️",
            disabled=True,
            custom_id="help_back",
        )
        self.back_button.callback = self.back_callback
        self.add_item(self.back_button)

        github_button = discord.ui.Button(
            style=discord.ButtonStyle.link,
            label="Repositório no GitHub",
            emoji="🐙",
            url=GITHUB_REPO_URL,
        )
        self.add_item(github_button)
        self.message: discord.Message | None = None

    async def back_callback(self, interaction: discord.Interaction):
        """Restaura o embed inicial e desabilita o botão Voltar."""
        embed_inicial = self._build_main_embed()
        self.back_button.disabled = True
        await interaction.response.edit_message(embed=embed_inicial, view=self)

    def _build_main_embed(self) -> discord.Embed:
        """Constrói o embed inicial com contadores de categorias/comandos."""
        msgs = self.msgs
        categorias = self.locale.get("categorias", {})
        if not isinstance(categorias, dict):
            categorias = {}

        num_categorias = len(categorias)
        num_comandos = 0
        for dados in categorias.values():
            if isinstance(dados, dict):
                cmds = dados.get("comandos", [])
                if isinstance(cmds, list):
                    num_comandos += len(cmds)

        desc = msgs.get("main_description", "Selecione uma categoria abaixo.")
        if num_categorias > 0 or num_comandos > 0:
            desc += f"\n\n📂 {num_categorias} categorias · ⚡ {num_comandos} comandos"

        embed = discord.Embed(
            title=msgs.get("main_title", "Central de Ajuda"),
            description=desc,
            color=discord.Color.blurple(),
        )
        icon_url = self.bot_user.display_avatar.url if self.bot_user.display_avatar else None
        embed.set_thumbnail(url=icon_url)
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icon_url)
        return embed

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item
    ):
        logger.error(f"Erro no HelpView: {error}\n{traceback.format_exc()}")
        if not interaction.response.is_done():
            await interaction.response.send_message(
                "Ocorreu um erro ao processar sua solicitação.", ephemeral=True
            )


# ------------------------------------------------------------
# Cog principal
# ------------------------------------------------------------
class HelpCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self._cached_locale = None 

    def _get_locale(self) -> dict:
        """Obtém e cacheia o locale de ajuda. Retorna um dicionário válido mesmo se falhar."""
        if self._cached_locale is not None:
            return self._cached_locale

        try:
            locale = self.bot.config.get_locale("help", default=DEFAULT_HELP_LOCALE)
        except Exception as e:
            logger.error(f"Falha ao obter locale de ajuda: {e}")
            locale = DEFAULT_HELP_LOCALE

        if not isinstance(locale, dict):
            locale = DEFAULT_HELP_LOCALE

        if not isinstance(locale.get("categorias"), dict):
            locale["categorias"] = {}

        if not isinstance(locale.get("messages"), dict):
            locale["messages"] = {}

        self._cached_locale = locale
        return locale

    def _relevance_score(self, name: str, desc: str, current: str) -> int:
        """Calcula a relevância de uma categoria para ordenação no autocomplete.
        Pontuação mais baixa = mais relevante.
        """
        current_lower = current.lower()
        name_lower = name.lower()
        desc_lower = desc.lower()

        # Match exato no nome
        if current_lower == name_lower:
            return 0
        # Começa com a string no nome
        if name_lower.startswith(current_lower):
            return 1
        # Contém a string no nome
        if current_lower in name_lower:
            return 2
        # Contém na descrição
        if current_lower in desc_lower:
            return 3
        # Sem match
        return 9

    async def categoria_autocomplete(
        self, interaction: discord.Interaction, current: str
    ) -> list[app_commands.Choice[str]]:
        locale = self._get_locale()
        categorias = locale.get("categorias", {})

        scored = []
        for key, dados in categorias.items():
            if not isinstance(dados, dict):
                continue
            nome = dados.get("nome", key)
            desc = dados.get("descricao", "")
            score = self._relevance_score(nome, desc, current)
            if score <= 3:  # Só inclui se teve algum matc
                label = nome.split(maxsplit=1)[-1] if " " in nome else nome
                scored.append((score, label[:100], key))

        # Ordena por score (menor = melhor) e limita a 2
        scored.sort(key=lambda x: x[0])
        choices = [app_commands.Choice(name=label, value=key) for _, label, key in scored[:25]]
        return choices

    @app_commands.command(
        name="help",
        description="Mostra o painel interativo de comandos do bot.",
    )
    @app_commands.describe(categoria="Vá direto para uma categoria específica.")
    @app_commands.autocomplete(categoria=categoria_autocomplete)
    async def help_command(
        self, interaction: discord.Interaction, categoria: str | None = None
    ):
        locale = self._get_locale()
        msgs = locale.get("messages", {})

        if categoria:
            dados_cat = locale.get("categorias", {}).get(categoria)
            if not dados_cat:
                erro = msgs.get("invalid_category", "Categoria '{cat}' inválida.").replace(
                    "{cat}", categoria
                )
                await interaction.response.send_message(erro, ephemeral=True)
                return

            dropdown_dummy = HelpDropdown(locale, self.bot.user)
            embed = dropdown_dummy._build_category_embed(categoria, dados_cat, msgs)
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        categorias = locale.get("categorias", {})
        if not isinstance(categorias, dict) or not categorias:
            embed = discord.Embed(
                title=msgs.get("main_title", "Central de Ajuda"),
                description="⚠️ Nenhuma categoria de comandos disponível no momento.",
                color=discord.Color.blurple(),
            )
            icon_url = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
            embed.set_thumbnail(url=icon_url)
            await interaction.response.send_message(embed=embed, ephemeral=True)
            return

        view = HelpView(locale, self.bot.user)
        embed_inicial = view._build_main_embed()
        await interaction.response.send_message(embed=embed_inicial, view=view, ephemeral=True)
        view.message = await interaction.original_response()

async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))
