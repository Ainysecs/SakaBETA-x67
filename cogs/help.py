import discord
from discord import app_commands
from discord.ext import commands
import logging
import traceback
import re
from typing import Optional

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
        "error_message": "Ocorreu um erro ao processar sua solicitação.",
    },
}

GITHUB_REPO_URL = "https://github.com/Ainysecs/SakaBOT"
INLINE_SPLIT_THRESHOLD = 6
MAX_CATEGORIES_IN_DROPDOWN = 25
MAX_FIELD_LENGTH = 1024


def build_category_embed(
    bot_user: Optional[discord.ClientUser],
    key: str,
    dados_cat: dict,
    msgs: dict
) -> discord.Embed:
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
    else:
        # Divide em campos de no máximo 1024 caracteres
        campos = []
        campo_atual = []
        tamanho_atual = 0
        
        for linha in linhas_formatadas:
            tamanho_linha = len(linha) + 1  # +1 para o \n
            if tamanho_atual + tamanho_linha > MAX_FIELD_LENGTH and campo_atual:
                campos.append("\n".join(campo_atual))
                campo_atual = [linha]
                tamanho_atual = tamanho_linha
            else:
                campo_atual.append(linha)
                tamanho_atual += tamanho_linha
        
        if campo_atual:
            campos.append("\n".join(campo_atual))

        # Distribui os campos em pares inline
        for i, campo in enumerate(campos):
            if len(campos) > 1:
                nome_campo = f"Comandos ({i + 1}/{len(campos)})"
            else:
                nome_campo = "Comandos"
            embed.add_field(
                name=nome_campo,
                value=campo[:MAX_FIELD_LENGTH],
                inline=len(campos) > 1
            )

    if bot_user:
        icon_url = bot_user.display_avatar.url if bot_user.display_avatar else None
        if icon_url:
            embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icon_url)
        else:
            embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"))
    else:
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"))
    
    return embed


# ------------------------------------------------------------
# Dropdown com autocomplete
# ------------------------------------------------------------
class HelpDropdown(discord.ui.Select):
    def __init__(self, locale: dict, bot_user: Optional[discord.ClientUser]):
        self.locale = locale
        self.categorias = locale.get("categorias", {})
        self.bot_user = bot_user
        msgs = locale.get("messages", {})

        options = []
        for key, dados in self.categorias.items():
            if not isinstance(dados, dict):
                continue
            nome_completo = dados.get("nome", key)
            
            # Extrai emoji se presente no início
            emoji_match = re.match(r'^(\S+)\s+(.*)', nome_completo)
            if emoji_match and not emoji_match.group(1).isascii():
                emoji = emoji_match.group(1)
                label = emoji_match.group(2)
            else:
                emoji = None
                label = nome_completo
            
            label = label[:100]
            if not label:
                label = key[:100]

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
            options=options[:MAX_CATEGORIES_IN_DROPDOWN],
        )

    async def callback(self, interaction: discord.Interaction):
        categoria_key = self.values[0]
        msgs = self.locale.get("messages", {})
        dados_cat = self.categorias.get(categoria_key, {})
        embed = build_category_embed(self.bot_user, categoria_key, dados_cat, msgs)

        view: HelpView = self.view
        if view and hasattr(view, "back_button"):
            view.back_button.disabled = False

        await interaction.response.edit_message(embed=embed, view=view)


# ------------------------------------------------------------
# View com botões e dropdown
# ------------------------------------------------------------
class HelpView(discord.ui.View):
    def __init__(self, locale: dict, bot_user: Optional[discord.ClientUser]):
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
        self.message: Optional[discord.Message] = None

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
        num_subcomandos = 0
        
        for dados in categorias.values():
            if isinstance(dados, dict):
                cmds = dados.get("comandos", [])
                if isinstance(cmds, list):
                    num_comandos += len(cmds)
                    for cmd in cmds:
                        if isinstance(cmd, dict):
                            subs = cmd.get("subcomandos", [])
                            if isinstance(subs, list):
                                num_subcomandos += len(subs)

        desc = msgs.get("main_description", "Selecione uma categoria abaixo.")
        if num_categorias > 0 or num_comandos > 0:
            desc += f"\n\n📂 {num_categorias} categorias · ⚡ {num_comandos} comandos"
            if num_subcomandos > 0:
                desc += f" · 🔧 {num_subcomandos} subcomandos"

        embed = discord.Embed(
            title=msgs.get("main_title", "Central de Ajuda"),
            description=desc,
            color=discord.Color.blurple(),
        )
        
        if self.bot_user:
            icon_url = self.bot_user.display_avatar.url if self.bot_user.display_avatar else None
            if icon_url:
                embed.set_thumbnail(url=icon_url)
                embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"), icon_url=icon_url)
                return embed
        
        embed.set_footer(text=msgs.get("footer", "Sistema de Ajuda"))
        return embed

    async def on_timeout(self):
        for child in self.children:
            # Não desabilita botões de link
            if isinstance(child, discord.ui.Button) and child.style == discord.ButtonStyle.link:
                continue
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
                self.msgs.get("error_message", "Ocorreu um erro ao processar sua solicitação."),
                ephemeral=True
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

    def invalidate_locale_cache(self):
        """Limpa o cache do locale, forçando uma nova leitura na próxima chamada."""
        self._cached_locale = None

    @app_commands.command(
        name="help",
        description="Mostra o painel interativo de comandos do bot.",
    )
    async def help_command(self, interaction: discord.Interaction):
        """Comando principal de ajuda. Mostra categorias interativas."""
        try:
            locale = self._get_locale()
            msgs = locale.get("messages", {})
            categorias = locale.get("categorias", {})

            # Verifica se há categorias disponíveis
            if not isinstance(categorias, dict) or not categorias:
                embed = discord.Embed(
                    title=msgs.get("main_title", "Central de Ajuda"),
                    description="⚠️ Nenhuma categoria de comandos disponível no momento.",
                    color=discord.Color.blurple(),
                )
                if self.bot.user:
                    icon_url = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
                    if icon_url:
                        embed.set_thumbnail(url=icon_url)
                await interaction.response.send_message(embed=embed, ephemeral=True)
                return

            # Cria a view interativa com dropdown
            view = HelpView(locale, self.bot.user)
            embed_inicial = view._build_main_embed()
            await interaction.response.send_message(embed=embed_inicial, view=view, ephemeral=True)
            
            # Salva a mensagem para permitir edição futura (timeout)
            view.message = await interaction.original_response()
            
        except Exception as e:
            logger.error(f"Erro no comando help: {e}\n{traceback.format_exc()}")
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    msgs.get("error_message", "Ocorreu um erro ao processar sua solicitação."),
                    ephemeral=True
                )


async def setup(bot: commands.Bot):
    await bot.add_cog(HelpCog(bot))