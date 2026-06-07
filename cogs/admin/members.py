import os
import json
import discord
import asyncio
import gspread
from discord import app_commands
from discord.ext import commands

import logging

logger = logging.getLogger('saka.cogs.members')

# ==========================================
#    SISTEMA DE PAGINAÇÃO POR BOTÕES
# ==========================================
class PaginatorView(discord.ui.View):
    def __init__(self, embeds: list[discord.Embed]):
        super().__init__(timeout=180)  # 3 minutos
        self.embeds = embeds
        self.current_page = 0
        self._update_buttons()

    def _update_buttons(self):
        if len(self.embeds) <= 1:
            self.clear_items()
            return
        self.previous_page.disabled = (self.current_page == 0)
        self.next_page.disabled = (self.current_page == len(self.embeds) - 1)

    @discord.ui.button(label="◀ Anterior", style=discord.ButtonStyle.grey)
    async def previous_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            self._update_buttons()
            await interaction.response.edit_message(embed=self.embeds[self.current_page], view=self)
        else:
            await interaction.response.defer()

    @discord.ui.button(label="Próximo ▶", style=discord.ButtonStyle.grey)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < len(self.embeds) - 1:
            self.current_page += 1
            self._update_buttons()
            await interaction.response.edit_message(embed=self.embeds[self.current_page], view=self)
        else:
            await interaction.response.defer()


# ==========================================
#    VIEW PERSISTENTE DO MURAL PÚBLICO
# ==========================================
class PersistentMemberMuralView(discord.ui.View):
    def __init__(self, cog: commands.Cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Ver Lista de Membros", style=discord.ButtonStyle.blurple, custom_id="mural_member_list_btn_v1", emoji="👥")
    async def view_list(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        
        try:
            embeds = await self.cog.gerar_embeds_membros()
            
            if not embeds:
                msg = self.cog._get_msg("responses.empty_list", "🌵 A lista de membros está vazia no momento.")
                await interaction.followup.send(msg, ephemeral=True)
                return

            view = PaginatorView(embeds)
            await interaction.followup.send(embed=embeds[0], view=view, ephemeral=True)
            
        except Exception as e:
            msg = self.cog._get_msg("errors.panel_error", "⚠️ Erro ao carregar o painel: `{e}`").format(e=e)
            await interaction.followup.send(msg, ephemeral=True)


# ==========================================
#      COG PRINCIPAL DE GERENCIAMENTO
# ==========================================
class GerenciadorMembros(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.gc = None
        self.sh = None
        self.ws = None

        self._cache = []
        self._cache_carregado = False

    def _get_msg(self, path: str, default: str) -> str:
        idioma = getattr(self.bot, 'idioma_base', 'pt_br')
        caminho_completo = f"locales.{idioma}.admin.members.{path}"
        return str(self.bot.config.get(caminho_completo, default))

    async def cog_load(self):
        self.bot.add_view(PersistentMemberMuralView(self))

        try:
            google_creds_json = os.environ.get("GOOGLE_CREDENTIALS")

            if not google_creds_json:
                logger.error("[SISTEMA MEMBERS ERRO] GOOGLE_CREDENTIALS ausente no .env!")
                return

            credenciais_dict = json.loads(google_creds_json)

            self.gc = await asyncio.to_thread(gspread.service_account_from_dict, credenciais_dict)
            self.sh = await asyncio.to_thread(self.gc.open, self._get_msg("config.sheet_name", "NerdsSEDEXO"))
            self.ws = await asyncio.to_thread(self.sh.worksheet, self._get_msg("config.worksheet_name", "Membros"))

            await self._atualizar_cache()
            logger.info("[SISTEMA MEMBERS] Conexão com Google Sheets estabelecida e cache alimentado!")
        except Exception as e:
            logger.error(f"[SISTEMA MEMBERS ERRO] Falha crítica ao iniciar conexão: {e}")

    async def _atualizar_cache(self):
        if self.ws:
            self._cache = await asyncio.to_thread(
                self.ws.get_all_records, 
                expected_headers=['MEMBRO', 'FUNCAO', 'DESCRICAO']
            )
            self._cache = [linha for linha in self._cache if str(linha.get('MEMBRO', '')).strip()]
            self._cache_carregado = True

    async def gerar_embeds_membros(self) -> list[discord.Embed]:
        if not self.ws:
            raise RuntimeError(self._get_msg("errors.no_connection", "Sem conexão ativa com o Google Sheets."))

        if not self._cache_carregado or not self._cache:
            await self._atualizar_cache()

        registros = self._cache
        if not registros:
            return []

        embeds = []
        titulo = self._get_msg("embed.list_title", "🤓 Os Nerds do Grupo")
        mascote_url = self._get_msg("config.mascot_url", "https://i.pinimg.com/736x/30/e1/1c/30e11c78a6661cd42dd1f5390aa4bbd3.jpg")

        current_embed = discord.Embed(title=titulo, color=0x2b2d31)
        current_embed.set_thumbnail(url=mascote_url)

        field_count = 0
        for linha in registros:
            nome = linha.get('MEMBRO', 'Desconhecido')
            funcao = linha.get('FUNCAO', 'Sem Função')
            desc = linha.get('DESCRICAO', '...')

            if field_count >= 4:
                embeds.append(current_embed)
                current_embed = discord.Embed(title=f"{titulo} (Continuação)", color=0x2b2d31)
                current_embed.set_thumbnail(url=mascote_url)
                field_count = 0

            current_embed.add_field(
                name=f"👤 {nome}", 
                value=f"**{funcao}**\n*{desc}*\n\u200b", 
                inline=False
            )
            field_count += 1

        embeds.append(current_embed)
        
        footer_base = self._get_msg("embed.footer", "SAKAnagem Enterprise • 2026")
        for i, emb in enumerate(embeds):
            emb.set_footer(text=f"Página {i+1}/{len(embeds)} • {footer_base}")

        return embeds

    member_group = app_commands.Group(
        name="member", 
        description="Gerenciamento da Elite.",
        default_permissions=discord.Permissions(manage_guild=True)
    )

    # ---------------------------------------------------------
    #                  COMANDO: /member list
    # ---------------------------------------------------------
    @member_group.command(name="list", description="[ADMIN] Envia o mural oficial fixo de membros.")
    async def list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)

        if not self.ws:
            msg = self._get_msg("errors.no_connection", "❌ Erro crítico: Sem conexão com o banco.")
            return await interaction.followup.send(msg, ephemeral=True)

        try:
            embed_mural = discord.Embed(
                title=self._get_msg("mural.title", "🏆 Galeria de Membros Oficiais"),
                description=self._get_msg("mural.desc", "Clique no botão abaixo para consultar a lista.\n*Nota: O painel é privado.*"),
                color=0x2b2d31
            )
            
            banner_url = self._get_msg("config.banner_url", "https://i.pinimg.com/originals/26/3e/3f/263e3f082246cb9cc522bedf09ccb80c.gif")
            embed_mural.set_image(url=banner_url)
            embed_mural.set_footer(text=self._get_msg("mural.footer", "Painel de Consulta Operacional"))

            view = PersistentMemberMuralView(self)
            await interaction.followup.send(embed=embed_mural, view=view)

        except Exception as e:
            msg = self._get_msg("errors.deploy_error", "⚠️ Erro ao implantar o mural: `{e}`").format(e=e)
            await interaction.followup.send(msg, ephemeral=True)

    # ---------------------------------------------------------
    #                   COMANDOS DE MANUTENÇÃO
    # ---------------------------------------------------------
    @member_group.command(name="add", description="[ADMIN] Adiciona um novo membro.")
    async def add(self, interaction: discord.Interaction, nome: str, funcao: str, descricao: str):
        await interaction.response.defer(ephemeral=True)

        try:
            linha_insercao = [nome, funcao, descricao]
            await asyncio.to_thread(self.ws.append_row, linha_insercao)

            novo_registro = {'MEMBRO': nome, 'FUNCAO': funcao, 'DESCRICAO': descricao}
            self._cache.append(novo_registro)
            self._cache_carregado = True

            asyncio.create_task(self._atualizar_cache())
            msg = self._get_msg("responses.add_success", "✅ **{nome}** foi enviado para o Mural da Vergonha.").format(nome=nome)
            await interaction.followup.send(msg)

        except Exception as e:
            erro_msg = str(e).lower()
            if "validation" in erro_msg or "violates" in erro_msg or "400" in erro_msg:
                msg = self._get_msg("errors.add_rejected", "🚨 **Acesso Negado!** A planilha rejeitou a entrada.")
            else:
                msg = self._get_msg("errors.generic", "❌ Ocorreu um erro inesperado: `{e}`").format(e=e)
            await interaction.followup.send(msg)

    @member_group.command(name="remove", description="[ADMIN] Remove um membro.")
    async def remove(self, interaction: discord.Interaction, nome: str):
        await interaction.response.defer(ephemeral=True)

        celula = await asyncio.to_thread(self.ws.find, nome, in_column=1)
        if celula:
            await asyncio.to_thread(self.ws.delete_rows, celula.row)
            self._cache = [r for r in self._cache if str(r.get('MEMBRO')).lower() != nome.lower()]

            asyncio.create_task(self._atualizar_cache())
            msg = self._get_msg("responses.remove_success", "🗑️ **{nome}** removido com sucesso.").format(nome=nome)
            await interaction.followup.send(msg)
        else:
            msg = self._get_msg("errors.not_found", "❌ Membro não encontrado.")
            await interaction.followup.send(msg)

    @member_group.command(name="edit", description="[ADMIN] Edita um membro.")
    async def edit(self, interaction: discord.Interaction, nome_atual: str, novo_nome: str = None, nova_funcao: str = None, nova_descricao: str = None):
        await interaction.response.defer(ephemeral=True)

        celula = await asyncio.to_thread(self.ws.find, nome_atual, in_column=1)
        if not celula: 
            msg = self._get_msg("errors.not_found", "❌ Não achei esse nerd.")
            return await interaction.followup.send(msg)

        old = next((r for r in self._cache if str(r.get('MEMBRO')).lower() == nome_atual.lower()), {})

        final_n = novo_nome or nome_atual
        final_f = nova_funcao or old.get('FUNCAO', '')
        final_d = nova_descricao or old.get('DESCRICAO', '')

        try:
            range_update = f"A{celula.row}:C{celula.row}"
            await asyncio.to_thread(self.ws.update, values=[[final_n, final_f, final_d]], range_name=range_update)

            for r in self._cache:
                if str(r.get('MEMBRO')).lower() == nome_atual.lower():
                    r['MEMBRO'] = final_n
                    r['FUNCAO'] = final_f
                    r['DESCRICAO'] = final_d
                    break

            asyncio.create_task(self._atualizar_cache())
            msg = self._get_msg("responses.edit_success", "📝 Dados de **{nome}** atualizados.").format(nome=nome_atual)
            await interaction.followup.send(msg)

        except Exception as e:
            msg = self._get_msg("errors.generic", "⚠️ Erro ao atualizar a planilha: `{e}`").format(e=e)
            await interaction.followup.send(msg)

async def setup(bot: commands.Bot):
    await bot.add_cog(GerenciadorMembros(bot))
