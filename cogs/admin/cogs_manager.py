import asyncio
import importlib
import logging
import textwrap
import time
import traceback
from pathlib import Path
from collections import defaultdict

import discord
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.cogs_manager')

DEFAULT_MSGS = {
    # Status / Painel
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
    "errors.not_owner": "❌ Apenas o dono do bot pode usar este comando.",
    "errors.generic_error": "❌ Ocorreu um erro ao gerar o relatório.",

    # Load / Unload / Reload
    "reload.success_title": "✅ Sucesso",
    "reload.success_desc": "Módulo `{cog_path}` recarregado com sucesso.",
    "reload.all_success": "✅ Módulos recarregados: **{sucessos}**",
    "reload.all_fail_title": "⚠️ Falhas",
    "reload.self_reload": "❌ Não posso me recarregar!",
    "reload.not_loaded": "❌ O módulo `{cog_path}` não está carregado.",
    "reload.confirm_title": "⚠️ Confirmação necessária",
    "reload.confirm_all": "Deseja realmente recarregar **todos** os módulos?",
    "reload.confirm_unload": "Deseja realmente descarregar o módulo `{cog_path}`?",
    "reload.confirm_yes": "Confirmar",
    "reload.confirm_no": "Cancelar",
    "reload.time_field": "⏱️ Tempo de execução",
    "reload.time_value": "{elapsed:.2f}s",
    "reload.not_loaded_suggest": "❌ O módulo `{cog_path}` não está carregado. Use `/cogs load {cog_path}` para carregá-lo.",
    "reload.invalid_action": "❌ Ação inválida.",

    # Load
    "load.success_title": "✨ Novo Módulo",
    "load.success_desc": "Módulo `{cog_path}` carregado com sucesso.",
    "load.already_loaded": "❌ O módulo `{cog_path}` já está carregado.",

    # Unload
    "unload.success_title": "🗑️ Módulo Removido",
    "unload.success_desc": "Módulo `{cog_path}` descarregado com sucesso.",
    "unload.not_loaded": "❌ O módulo `{cog_path}` não está carregado.",

    # Erros comuns de extensão
    "err.not_found": "Arquivo para `{cog_path}` não encontrado.",
    "err.no_setup": "Falta a função `setup` em `{cog_path}`.",
    "err.syntax": "Erro de sintaxe em `{cog_path}`.",
    "err.bizarre": "Erro inesperado ao {acao} `{cog_path}`.",
    "err.internal": "Ocorreu uma falha no sistema ao tentar executar a operação.",
}

RELOAD_MSGS = DEFAULT_MSGS


class CogsManager(commands.Cog):
    """Gerenciamento completo de módulos: status, load, unload e reload."""

    MAX_EMBED_FIELD_LENGTH = 1024
    MAX_FIELDS_PER_EMBED = 5

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.cogs_dir = self._find_cogs_directory()
        self._reload_lock = asyncio.Lock()  

    # ---------------------------------------------------------------------
    # MÉTODOS AUXILIARES GERAIS
    # ---------------------------------------------------------------------
    def _find_cogs_directory(self) -> Path:
        """Localiza a pasta 'cogs'."""
        current_file = Path(__file__).resolve()
        base_dir = current_file.parent

        if base_dir.name == "cogs":
            return base_dir

        candidate = base_dir.parent / "cogs"
        if candidate.exists():
            return candidate

        fallback = Path("cogs")
        if fallback.exists():
            return fallback

        return fallback

    def _get_msgs(self) -> dict:
        """Retorna as mensagens localizadas para o módulo."""
        return self.bot.config.get_locale("admin.cogs_manager", DEFAULT_MSGS)

    def _truncate_line(self, line: str, max_len: int = 100) -> str:
        return textwrap.shorten(line, width=max_len, placeholder="...")

    def _normalize_cog_name(self, cog_input: str) -> str:
        """Normaliza o nome do módulo para o formato 'cogs.nome'."""
        cog = cog_input.lower().strip()
        for prefix in ("cog:", "cogs.", "cog."):
            if cog.startswith(prefix):
                cog = cog[len(prefix):]
                break
        # Remove extensão .py se presente
        if cog.endswith(".py"):
            cog = cog[:-3]
        cog = cog.replace("/", ".")
        cog = cog.replace("\\", ".")
        return f"cogs.{cog}"

    def _format_traceback(self, erro: Exception) -> str:
        """Formata um traceback para exibição no Discord."""
        tb = "".join(traceback.format_exception(type(erro), erro, erro.__traceback__))
        tb = tb.replace("```", "'''").replace("`", "'")
        if len(tb) > 1000:
            tb = tb[:1000] + "\n\n[... O erro era grande demais e foi cortado por segurança ...]"
        return tb

    async def _is_owner(self, interaction: discord.Interaction) -> bool:
        return await self.bot.is_owner(interaction.user)

    # ---------------------------------------------------------------------
    # GERENCIAMENTO DE MÓDULOS
    # ---------------------------------------------------------------------
    async def _load_extension(self, cog_path: str) -> tuple[bool, Exception | None]:
        """Carrega um módulo, retorna (sucesso, erro)."""
        try:
            await self.bot.load_extension(cog_path)
            return True, None
        except Exception as e:
            return False, e

    async def _unload_extension(self, cog_path: str) -> tuple[bool, Exception | None]:
        """Descarrega um módulo, retorna (sucesso, erro)."""
        try:
            await self.bot.unload_extension(cog_path)
            return True, None
        except Exception as e:
            return False, e

    async def _reload_extension(self, cog_path: str) -> tuple[bool, Exception | None]:
        """Recarrega um módulo, retorna (sucesso, erro)."""
        try:
            await self.bot.reload_extension(cog_path)
            return True, None
        except Exception as e:
            return False, e

    async def _execute_with_timing(self, operation, *args, **kwargs) -> tuple[bool, Exception | None, float]:
        """Executa uma operação e mede o tempo."""
        start = time.perf_counter()
        success, error = await operation(*args, **kwargs)
        elapsed = time.perf_counter() - start
        return success, error, elapsed

    async def _handle_extension_error(
        self,
        interaction: discord.Interaction,
        cog_path: str,
        error: Exception,
        action: str  # 'carregar', 'descarregar', 'recarregar'
    ) -> None:
        """Trata erros comuns de extensão e envia embed."""
        msgs = self._get_msgs()
        embed = discord.Embed(title=msgs["reload.success_title"].replace("✅ Sucesso", "❌ Erro"), color=discord.Color.red())

        if isinstance(error, commands.ExtensionNotFound):
            embed.description = msgs["err.not_found"].format(cog_path=cog_path)
        elif isinstance(error, commands.NoEntryPointError):
            embed.description = msgs["err.no_setup"].format(cog_path=cog_path)
        elif isinstance(error, commands.ExtensionFailed):
            erro_real = getattr(error, 'original', error)
            tb = self._format_traceback(erro_real)
            embed.description = msgs["err.syntax"].format(cog_path=cog_path)
            embed.add_field(name="Traceback", value=f"```py\n{tb}\n```", inline=False)
            logger.error(f"Falha crítica ao {action} '{cog_path}': {erro_real}", exc_info=True)
        else:
            tb = self._format_traceback(error)
            embed.description = msgs["err.bizarre"].format(acao=action, cog_path=cog_path)
            embed.add_field(name="Detalhes", value=f"```py\n{tb}\n```", inline=False)
            logger.error(f"Erro imprevisto ao {action} '{cog_path}': {error}", exc_info=True)

        await interaction.followup.send(embed=embed, ephemeral=True)

    # ---------------------------------------------------------------------
    # GRUPO DE COMANDOS
    # ---------------------------------------------------------------------
    @app_commands.command(
        name="cogs",
        description="[DEV] Gerenciamento de módulos (status, load, unload, reload)"
    )
    @app_commands.guild_only()
    @app_commands.default_permissions(administrator=True)
    async def cogs(self, interaction: discord.Interaction):
        """Comando pai, não executável diretamente."""
        pass

    # =====================================================================
    # SUBCOMANDO: status
    # =====================================================================
    @cogs.command(name="status", description="[DEV] Exibe o painel com o status de todos os módulos")
    @app_commands.checks.has_permissions(administrator=True)
    @app_commands.checks.cooldown(1, 15.0, key=lambda i: i.user.id)
    async def cogs_status(self, interaction: discord.Interaction) -> None:
        """Mostra o painel de módulos, categorizado por pasta."""
        await interaction.response.defer(ephemeral=True)

        msgs = self._get_msgs()

        if not self.cogs_dir.exists() or not self.cogs_dir.is_dir():
            logger.warning("Cogs directory not found: %s", self.cogs_dir)
            await interaction.followup.send(msgs["errors.dir_not_found"], ephemeral=True)
            return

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

        embeds = self._build_embeds(categorias, msgs, total_online, total_encontrados)

        if len(embeds) <= 10:
            await interaction.followup.send(
                content=msgs["responses.relatorio_sucesso"],
                embeds=embeds,
                ephemeral=True
            )
        else:
            for i, embed in enumerate(embeds):
                content = msgs["responses.relatorio_sucesso"] if i == 0 else None
                await interaction.followup.send(
                    content=content,
                    embed=embed,
                    ephemeral=True
                )

        logger.info("Module report generated by %s", interaction.user)

    # =====================================================================
    # SUBCOMANDO: load
    # =====================================================================
    @cogs.command(name="load", description="[DEV] Carrega um módulo")
    @app_commands.describe(modulo="Nome do módulo (ex: moderation.clear)")
    @app_commands.checks.cooldown(2, 30.0, key=lambda i: i.user.id)
    async def cogs_load(self, interaction: discord.Interaction, modulo: str) -> None:
        await interaction.response.defer(ephemeral=True)

        if not await self._is_owner(interaction):
            msgs = self._get_msgs()
            await interaction.followup.send(msgs["errors.not_owner"], ephemeral=True)
            return

        cog_path = self._normalize_cog_name(modulo)
        msgs = self._get_msgs()

        # Verifica se já está carregado
        if cog_path in self.bot.extensions:
            embed = discord.Embed(
                title=msgs["reload.success_title"].replace("✅ Sucesso", "ℹ️ Aviso"),
                description=msgs["load.already_loaded"].format(cog_path=cog_path),
                color=discord.Color.orange()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        success, error, elapsed = await self._execute_with_timing(self._load_extension, cog_path)

        if success:
            embed = discord.Embed(
                title=msgs["load.success_title"],
                description=msgs["load.success_desc"].format(cog_path=cog_path),
                color=discord.Color.green()
            )
            embed.add_field(name=msgs["reload.time_field"], value=msgs["reload.time_value"].format(elapsed=elapsed))
            await interaction.followup.send(embed=embed, ephemeral=True)
            logger.info(f"Module '{cog_path}' loaded by {interaction.user}")
        else:
            await self._handle_extension_error(interaction, cog_path, error, "carregar")

    # =====================================================================
    # SUBCOMANDO: unload
    # =====================================================================
    @cogs.command(name="unload", description="[DEV] Descarrega um módulo")
    @app_commands.describe(modulo="Nome do módulo (ex: moderation.clear)")
    @app_commands.checks.cooldown(2, 30.0, key=lambda i: i.user.id)
    async def cogs_unload(self, interaction: discord.Interaction, modulo: str) -> None:
        await interaction.response.defer(ephemeral=True)

        if not await self._is_owner(interaction):
            msgs = self._get_msgs()
            await interaction.followup.send(msgs["errors.not_owner"], ephemeral=True)
            return

        cog_path = self._normalize_cog_name(modulo)
        msgs = self._get_msgs()

        # Impede descarregar o próprio CogsManager
        if cog_path == self.__module__:
            embed = discord.Embed(
                title=msgs["reload.success_title"].replace("✅ Sucesso", "❌ Erro"),
                description=msgs["reload.self_reload"],
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # Verifica se está carregado
        if cog_path not in self.bot.extensions:
            embed = discord.Embed(
                title=msgs["reload.success_title"].replace("✅ Sucesso", "❌ Erro"),
                description=msgs["unload.not_loaded"].format(cog_path=cog_path),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # Confirmação
        view = ConfirmView(interaction.user.id, msgs)
        await interaction.followup.send(
            embed=discord.Embed(
                title=msgs["reload.confirm_title"],
                description=msgs["reload.confirm_unload"].format(cog_path=cog_path),
                color=discord.Color.orange()
            ),
            view=view,
            ephemeral=True
        )
        await view.wait()
        if not view.value:
            return

        success, error, elapsed = await self._execute_with_timing(self._unload_extension, cog_path)

        if success:
            embed = discord.Embed(
                title=msgs["unload.success_title"],
                description=msgs["unload.success_desc"].format(cog_path=cog_path),
                color=discord.Color.blue()
            )
            embed.add_field(name=msgs["reload.time_field"], value=msgs["reload.time_value"].format(elapsed=elapsed))
            await interaction.followup.send(embed=embed, ephemeral=True)
            logger.info(f"Module '{cog_path}' unloaded by {interaction.user}")
        else:
            await self._handle_extension_error(interaction, cog_path, error, "descarregar")

    # =====================================================================
    # SUBCOMANDO: reload
    # =====================================================================
    @cogs.command(name="reload", description="[DEV] Recarrega um módulo ou todos")
    @app_commands.describe(modulo="Nome do módulo (ou 'all' para todos)")
    @app_commands.checks.cooldown(2, 60.0, key=lambda i: i.user.id)
    async def cogs_reload(self, interaction: discord.Interaction, modulo: str = "all") -> None:
        await interaction.response.defer(ephemeral=True)

        if not await self._is_owner(interaction):
            msgs = self._get_msgs()
            await interaction.followup.send(msgs["errors.not_owner"], ephemeral=True)
            return

        msgs = self._get_msgs()
        if modulo.lower() == "all":
            # Confirmação
            view = ConfirmView(interaction.user.id, msgs)
            await interaction.followup.send(
                embed=discord.Embed(
                    title=msgs["reload.confirm_title"],
                    description=msgs["reload.confirm_all"],
                    color=discord.Color.orange()
                ),
                view=view,
                ephemeral=True
            )
            await view.wait()
            if not view.value:
                return

            async with self._reload_lock:
                sucessos = 0
                falhas = []
                start_all = time.perf_counter()

                # Recarrega todas as extensões, exceto a si mesmo
                for ext in list(self.bot.extensions.keys()):
                    if ext == self.__module__:
                        continue
                    try:
                        await self.bot.reload_extension(ext)
                        sucessos += 1
                    except Exception as e:
                        erro_real = getattr(e, 'original', e)
                        falhas.append(f"`{ext}`: {type(erro_real).__name__}")
                        logger.error(f"Falha ao recarregar '{ext}': {e}", exc_info=True)

                elapsed_all = time.perf_counter() - start_all

                cor = discord.Color.orange() if falhas else discord.Color.green()
                embed = discord.Embed(
                    title="🔄 Recarga Múltipla",
                    description=msgs["reload.all_success"].format(sucessos=sucessos),
                    color=cor
                )
                if falhas:
                    embed.add_field(
                        name=msgs["reload.all_fail_title"],
                        value="\n".join(falhas[:10]),
                        inline=False
                    )
                embed.add_field(
                    name=msgs["reload.time_field"],
                    value=msgs["reload.time_value"].format(elapsed=elapsed_all),
                    inline=False
                )
                await interaction.followup.send(embed=embed, ephemeral=True)
                logger.info(f"Bulk reload by {interaction.user}: {sucessos} success, {len(falhas)} failures")
            return

        # Recarregamento individual
        cog_path = self._normalize_cog_name(modulo)

        if cog_path == self.__module__:
            embed = discord.Embed(
                title=msgs["reload.success_title"].replace("✅ Sucesso", "❌ Erro"),
                description=msgs["reload.self_reload"],
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        # Se não estiver carregado, sugere load
        if cog_path not in self.bot.extensions:
            embed = discord.Embed(
                title=msgs["reload.success_title"].replace("✅ Sucesso", "❌ Erro"),
                description=msgs["reload.not_loaded_suggest"].format(cog_path=cog_path),
                color=discord.Color.red()
            )
            await interaction.followup.send(embed=embed, ephemeral=True)
            return

        success, error, elapsed = await self._execute_with_timing(self._reload_extension, cog_path)

        if success:
            embed = discord.Embed(
                title=msgs["reload.success_title"],
                description=msgs["reload.success_desc"].format(cog_path=cog_path),
                color=discord.Color.green()
            )
            embed.add_field(name=msgs["reload.time_field"], value=msgs["reload.time_value"].format(elapsed=elapsed))
            await interaction.followup.send(embed=embed, ephemeral=True)
            logger.info(f"Module '{cog_path}' reloaded by {interaction.user}")
        else:
            await self._handle_extension_error(interaction, cog_path, error, "recarregar")

    # =====================================================================
    # AUTOCOMPLETE PARA OS SUBCOMANDOS
    # =====================================================================
    async def _module_autocomplete(self, interaction: discord.Interaction, current: str, include_all: bool = False):
        """Autocomplete comum para módulos, mostrando carregados e disponíveis."""
        if not await self._is_owner(interaction):
            return []

        choices = []
        if include_all:
            choices.append(app_commands.Choice(name="🔄 all", value="all"))

        # Módulos carregados
        for ext in self.bot.extensions.keys():
            if ext == self.__module__:
                continue
            ext_limpo = ext.replace("cogs.", "")
            if current.lower() in ext_limpo.lower():
                choices.append(app_commands.Choice(name=f"✅ {ext_limpo}", value=ext_limpo))

        # Módulos disponíveis no diretório (não carregados)
        if self.cogs_dir.exists():
            for path in self.cogs_dir.rglob("*.py"):
                if path.name == "__init__.py" or path.name.startswith("_"):
                    continue
                modulo = ".".join(path.with_suffix("").parts)
                if modulo not in self.bot.extensions and modulo != self.__module__:
                    modulo_limpo = modulo.replace("cogs.", "")
                    if current.lower() in modulo_limpo.lower():
                        choices.append(app_commands.Choice(name=f"📁 {modulo_limpo}", value=modulo_limpo))
                        if len(choices) >= 25:
                            break

        return choices[:25]

    @cogs_load.autocomplete("modulo")
    async def load_autocomplete(self, interaction: discord.Interaction, current: str):
        return await self._module_autocomplete(interaction, current, include_all=False)

    @cogs_unload.autocomplete("modulo")
    async def unload_autocomplete(self, interaction: discord.Interaction, current: str):
        if not await self._is_owner(interaction):
            return []
        choices = []
        for ext in self.bot.extensions.keys():
            if ext == self.__module__:
                continue
            ext_limpo = ext.replace("cogs.", "")
            if current.lower() in ext_limpo.lower():
                choices.append(app_commands.Choice(name=f"✅ {ext_limpo}", value=ext_limpo))
        return choices[:25]

    @cogs_reload.autocomplete("modulo")
    async def reload_autocomplete(self, interaction: discord.Interaction, current: str):
        return await self._module_autocomplete(interaction, current, include_all=True)

    # =====================================================================
    # TRATAMENTO DE ERROS DO GRUPO
    # =====================================================================
    @cogs.error
    async def cogs_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        msgs = self._get_msgs()
        msg_final = msgs["errors.generic_error"]

        if isinstance(error, app_commands.MissingPermissions):
            msg_final = msgs["errors.missing_admin"]
        elif isinstance(error, app_commands.CommandOnCooldown):
            msg_final = msgs["errors.cooldown"].format(tempo=error.retry_after)
        elif isinstance(error, app_commands.CheckFailure):
            if not await self._is_owner(interaction):
                msg_final = msgs["errors.not_owner"]
            else:
                msg_final = msgs["errors.generic_error"]
        else:
            logger.error(f"Erro não tratado no /cogs: {error}", exc_info=True)

        if interaction.response.is_done():
            await interaction.followup.send(msg_final, ephemeral=True)
        else:
            await interaction.response.send_message(msg_final, ephemeral=True)

    # =====================================================================
    # BUILD DE EMBEDS PARA STATUS
    # =====================================================================
    def _build_embeds(
        self,
        categorias: dict[str, list[str]],
        msgs: dict,
        total_online: int,
        total_encontrados: int
    ) -> list[discord.Embed]:
        """Constrói uma lista de embeds respeitando os limites do Discord."""
        embeds = []
        current_embed = discord.Embed(
            title=msgs["embeds.title"],
            color=discord.Color.blue(),
            timestamp=discord.utils.utcnow()
        )
        field_count = 0
        total_categorias = len(categorias)

        for idx, (pasta, modulos) in enumerate(sorted(categorias.items())):
            modulos = sorted(modulos)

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

            if field_count >= self.MAX_FIELDS_PER_EMBED or idx == total_categorias - 1:
                part_number = len(embeds) + 1
                if idx == total_categorias - 1:
                    footer_text = (
                        f"{msgs['embeds.footer'].format(online=total_online, total=total_encontrados)} | "
                        f"{msgs['embeds.part'].format(atual=part_number, total='{total}')}"
                    )
                else:
                    footer_text = msgs["embeds.part"].format(atual=part_number, total='{total}')
                current_embed.set_footer(text=footer_text)
                embeds.append(current_embed)

                if idx < total_categorias - 1:
                    current_embed = discord.Embed(
                        title=msgs["embeds.title"],
                        color=discord.Color.blue(),
                        timestamp=discord.utils.utcnow()
                    )
                    field_count = 0

        total_parts = len(embeds)
        for embed in embeds:
            footer = embed.footer.text
            if "{total}" in footer:
                footer = footer.replace("{total}", str(total_parts))
                embed.set_footer(text=footer)

        return embeds

# ---------------------------------------------------------------------
# VIEW DE CONFIRMAÇÃO
# ---------------------------------------------------------------------
class ConfirmView(discord.ui.View):
    """View simples de confirmação (Sim/Não)."""

    def __init__(self, user_id: int, msgs: dict):
        super().__init__(timeout=30.0)
        self.user_id = user_id
        self.msgs = msgs
        self.value = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        return interaction.user.id == self.user_id

    @discord.ui.button(label="Confirmar", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = True
        self.stop()
        await interaction.response.defer()

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.value = False
        self.stop()
        await interaction.response.defer()


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(CogsManager(bot))
