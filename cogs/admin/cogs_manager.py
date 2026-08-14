import asyncio
import logging
import textwrap
from pathlib import Path
from collections import defaultdict

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.cogs_manager')

DEFAULT_MSGS = {
    "status.online": "✅ `{modulo}`",
    "status.offline": "❌ `{modulo}`",
    "embeds.title": "📊 Painel de Módulos",
    "embeds.folder": "📁 {pasta}",
    "embeds.footer": "{online}/{total} módulos carregados",
    "embeds.root_folder": "Raiz",
    "embeds.part": "Parte {atual}/{total}",
    "responses.relatorio_sucesso": "📋 Relatório gerado com sucesso!",
    "errors.dir_not_found": "❌ O diretório 'cogs' não foi encontrado.",
    "errors.no_categories": "Nenhum módulo encontrado.",
    "errors.corte_lista": "\n... (lista truncada)",
    "errors.missing_admin": "❌ Você precisa da permissão de **Administrador** para usar este comando.",
    "errors.cooldown": "⏳ Aguarde {tempo:.1f}s para usar este comando novamente.",
    "errors.not_owner": "❌ Apenas o dono do bot pode usar este comando.",  # reservado para uso futuro
    "errors.generic_error": "❌ Ocorreu um erro ao gerar o relatório."
}

class CogsManager(commands.Cog):
    """Módulo de Gerenciamento e Monitoramento de Cogs."""

    MAX_EMBED_FIELD_LENGTH = 1024
    MAX_FIELDS_PER_EMBED = 5  # mantém a legibilidade e evita limites

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.cogs_dir = self._find_cogs_directory()

    # ---------------------------------------------------------------------
    # MÉTODOS AUXILIARES
    # ---------------------------------------------------------------------
    def _find_cogs_directory(self) -> Path:
        """
        Localiza a pasta 'cogs' de forma robusta, sem depender do cwd.
        """
        current_file = Path(__file__).resolve()
        base_dir = current_file.parent

        # Se o arquivo está diretamente dentro da pasta 'cogs'
        if base_dir.name == "cogs":
            return base_dir

        # Caso contrário, assume que 'cogs' está um nível acima
        candidate = base_dir.parent / "cogs"
        if candidate.exists():
            return candidate

        # Fallback para o diretório de trabalho
        fallback = Path("cogs")
        if fallback.exists():
            return fallback

        # Retorna o fallback mesmo se não existir (será tratado no comando)
        return fallback

    def _get_msgs(self) -> dict:
        """Retorna as mensagens localizadas para o módulo."""
        return self.bot.config.get_locale("admin.cogs_manager", DEFAULT_MSGS)

    def _truncate_line(self, line: str, max_len: int = 100) -> str:
        """Trunca uma linha para caber no field sem quebrar o layout."""
        return textwrap.shorten(line, width=max_len, placeholder="...")

    # ---------------------------------------------------------------------
    # COMANDO: /cogs
    # ---------------------------------------------------------------------
    @app_commands.command(name="cogs", description="[ADMIN] Painel detalhado com o status de todos os módulos")
    @app_commands.guild_only()
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.cooldown(1, 15.0, key=lambda i: i.user.id)
    async def cogs(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)

        msgs = self._get_msgs()

        if not self.cogs_dir.exists() or not self.cogs_dir.is_dir():
            logger.warning("Cogs directory not found: %s", self.cogs_dir)
            await interaction.followup.send(msgs["errors.dir_not_found"], ephemeral=True)
            return

        # Varredura assíncrona para não bloquear o event loop
        paths = await asyncio.to_thread(list, self.cogs_dir.rglob("*.py"))

        carregados = set(self.bot.extensions.keys())
        categorias: dict[str, list[str]] = defaultdict(list)
        total_online = 0
        total_encontrados = 0

        for path in paths:
            if path.name == "__init__.py" or path.name.startswith("_"):
                continue

            modulo = ".".join(path.with_suffix("").parts)
            nome_pasta = (
                path.parent.name.capitalize()
                if path.parent != self.cogs_dir
                else msgs["embeds.root_folder"]
            )

            total_encontrados += 1
            if modulo in carregados:
                categorias[nome_pasta].append(msgs["status.online"].format(modulo=modulo))
                total_online += 1
            else:
                categorias[nome_pasta].append(msgs["status.offline"].format(modulo=modulo))

        if not categorias:
            embed = discord.Embed(
                title=msgs["embeds.title"],
                description=msgs["errors.no_categories"],
                color=discord.Color.blue(),
                timestamp=discord.utils.utcnow()
            )
            await interaction.followup.send(
                content=msgs["responses.relatorio_sucesso"],
                embed=embed,
                ephemeral=True
            )
            return

        # Gera embeds divididos em partes
        embeds = self._build_embeds(categorias, msgs, total_online, total_encontrados)

        # Envio dos embeds (máximo 10 por mensagem)
        if len(embeds) <= 10:
            await interaction.followup.send(
                content=msgs["responses.relatorio_sucesso"],
                embeds=embeds,
                ephemeral=True
            )
        else:
            # Envia em múltiplas mensagens
            for i, embed in enumerate(embeds):
                content = msgs["responses.relatorio_sucesso"] if i == 0 else None
                await interaction.followup.send(
                    content=content,
                    embed=embed,
                    ephemeral=True
                )

        logger.info("Module report generated by %s", interaction.user)

    def _build_embeds(
        self,
        categorias: dict[str, list[str]],
        msgs: dict,
        total_online: int,
        total_encontrados: int
    ) -> list[discord.Embed]:
        """
        Constrói uma lista de embeds respeitando os limites do Discord.
        """
        embeds = []
        current_embed = discord.Embed(
            title=msgs["embeds.title"],
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        field_count = 0
        total_categorias = len(categorias)

        for idx, (pasta, modulos) in enumerate(sorted(categorias.items())):
            # Ordena módulos dentro da categoria
            modulos = sorted(modulos)

            # Monta o valor do campo com truncamento
            valor_field = ""
            mensagem_corte = msgs["errors.corte_lista"]
            for mod in modulos:
                mod = self._truncate_line(mod)
                if len(valor_field) + len(mod) + len(mensagem_corte) + 1 > self.MAX_EMBED_FIELD_LENGTH:
                    valor_field += mensagem_corte
                    break
                valor_field += f"{mod}\n"

            nome_field = msgs["embeds.folder"].format(pasta=pasta)
            current_embed.add_field(name=nome_field, value=valor_field.strip(), inline=False)
            field_count += 1

            # Se atingiu o limite de campos ou é a última categoria, fecha o embed
            if field_count >= self.MAX_FIELDS_PER_EMBED or idx == total_categorias - 1:
                # Adiciona rodapé com numeração e, no último, o resumo
                part_number = len(embeds) + 1
                footer_text = msgs["embeds.part"].format(atual=part_number, total="?")  # corrigir depois
                if idx == total_categorias - 1:
                    footer_text = (
                        f"{msgs['embeds.footer'].format(online=total_online, total=total_encontrados)} | "
                        f"{msgs['embeds.part'].format(atual=part_number, total='X')}"
                    )
                current_embed.set_footer(text=footer_text)
                embeds.append(current_embed)

                # Prepara um novo embed para as próximas categorias, se houver
                if idx < total_categorias - 1:
                    current_embed = discord.Embed(
                        title=msgs["embeds.title"],
                        color=discord.Color.blue(),
                        timestamp=discord.utils.utcnow()
                    )
                    field_count = 0

        # Corrige o total de partes nos rodapés
        total_parts = len(embeds)
        for embed in embeds:
            footer = embed.footer.text
            if "?" in footer or "X" in footer:
                # Substitui o placeholder pelo total real
                if "?" in footer:
                    footer = footer.replace("?", str(total_parts))
                if "X" in footer:
                    footer = footer.replace("X", str(total_parts))
                embed.set_footer(text=footer)

        return embeds

    # ---------------------------------------------------------------------
    # TRATAMENTO DE ERROS
    # ---------------------------------------------------------------------
    @cogs.error
    async def cogs_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        msgs = self._get_msgs()
        msg_final = msgs["errors.generic_error"]

        if isinstance(error, app_commands.MissingPermissions):
            msg_final = msgs["errors.missing_admin"]
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg_final = msgs["errors.cooldown"].format(tempo=error.retry_after)
        else:
            logger.error("Unhandled error in /cogs: %s", error, exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(CogsManager(bot))