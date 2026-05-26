import os
import yaml
import discord
import asyncio
import gspread
from discord import app_commands
from discord.ext import commands

# ==========================================
# SISTEMA DE PAGINAÇÃO POR BOTÕES (UI)
# ==========================================
class PaginatorView(discord.ui.View):
    def __init__(self, embeds: list[discord.Embed]):
        super().__init__(timeout=180)
        self.embeds = embeds
        self.current_page = 0
        
        if len(embeds) <= 1:
            self.clear_items()

    @discord.ui.button(label="◀ Anterior", style=discord.ButtonStyle.grey)
    async def previous_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page > 0:
            self.current_page -= 1
            await interaction.response.edit_message(embed=self.embeds[self.current_page], view=self)
        else:
            await interaction.response.defer()

    @discord.ui.button(label="Próximo ▶", style=discord.ButtonStyle.grey)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.current_page < len(self.embeds) - 1:
            self.current_page += 1
            await interaction.response.edit_message(embed=self.embeds[self.current_page], view=self)
        else:
            await interaction.response.defer()

# ==========================================
# COG PRINCIPAL DE GERENCIAMENTO
# ==========================================
class GerenciadorMembros(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.gc = None
        self.sh = None
        self.ws = None
        
        # SISTEMA DE CACHE LOCAL
        self._cache = []
        self._cache_carregado = False
        
        # CARREGAMENTO DO ARQUIVO DE IDIOMA/FALAS
        self.locales = self._load_locales()

    def _load_locales(self):
        """Carrega as falas do arquivo YAML especificado."""
        
        caminho = "config/locales/pt_br/admin/members.yaml"
        if os.path.exists(caminho):
            with open(caminho, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        else:
            print(f"[AVISO] Arquivo de locale não encontrado em: {caminho}")
            return {"messages": {}} # Retorna vazio caso o arquivo não exista para não crashar

    async def cog_load(self):
        """Roda automaticamente quando o módulo liga, em background."""
        try:
            # Caminho para buscar as credenciais na pasta certa
            caminho_credenciais = 'config/locales/pt_br/admin/credenciais.json'
            self.gc = await asyncio.to_thread(gspread.service_account, filename=caminho_credenciais)
            self.sh = await asyncio.to_thread(self.gc.open, 'NerdsSEDEXO')
            self.ws = await asyncio.to_thread(self.sh.worksheet, 'Membros')
            
            await self._atualizar_cache()
            print("[SISTEMA MEMBERS] Conexão com Google Sheets estabelecida e cache alimentado!")
        except Exception as e:
            print(f"[SISTEMA MEMBERS ERRO] Falha crítica ao iniciar conexão com Planilha: {e}")

    async def _atualizar_cache(self):
        """Baixa os dados mais recentes da planilha para a memória do bot."""
        if self.ws:
            self._cache = await asyncio.to_thread(self.ws.get_all_records)
            self._cache_carregado = True

    member_group = app_commands.Group(name="member", description="Comandos restritos para gerenciar a elite da SEO.")

    # ---------------------------------------------------------
    # COMANDO: /member list
    # ---------------------------------------------------------
    @member_group.command(name="list", description="[ADMIN] Exibe a tabela oficial de membros.")
    async def list(self, interaction: discord.Interaction):
        await interaction.response.defer()

        if not self.ws:
            erro_msg = self.locales.get('messages', {}).get('spreadsheet_error', "Erro de Planilha.")
            return await interaction.followup.send(erro_msg, ephemeral=True)

        try:
            if not self._cache_carregado or not self._cache:
                await self._atualizar_cache()

            registros = self._cache

            if not registros:
                vazio_msg = self.locales.get('messages', {}).get('list_empty', "Lista vazia.")
                return await interaction.followup.send(vazio_msg)

            categorias = {}
            for linha in registros:
                nome = linha.get('MEMBRO', 'Desconhecido')
                funcao = linha.get('FUNCAO', 'Sem Função')
                desc = linha.get('DESCRICAO', 'Sem descrição.')

                if funcao not in categorias:
                    categorias[funcao] = []
                categorias[funcao].append(f"**{nome}**\n*{desc}*")

            embeds = []
            titulo = self.locales.get('messages', {}).get('list_title', "Membros")
            descricao = self.locales.get('messages', {}).get('list_description', "Tabela de membros.")
            
            current_embed = discord.Embed(title=titulo, description=descricao, color=0x2b2d31)
            field_count = 0

            for funcao, membros_lista in categorias.items():
                if field_count >= 4:
                    embeds.append(current_embed)
                    current_embed = discord.Embed(title=f"{titulo} (Continuação)", description=descricao, color=0x2b2d31)
                    field_count = 0
                
                texto_membros = "\n\n".join(membros_lista)
                if len(texto_membros) > 1024:
                    texto_membros = texto_membros[:1000] + "..."

                current_embed.add_field(name=funcao, value=texto_membros, inline=True)
                field_count += 1

            embeds.append(current_embed)

            for i, emb in enumerate(embeds):
                emb.set_footer(text=f"Página {i+1}/{len(embeds)} • SAKAnagem Enterprise • 2026")

            view = PaginatorView(embeds)
            await interaction.followup.send(embed=embeds[0], view=view)

        except Exception as e:
            msg_erro = self.locales.get('messages', {}).get('list_error', "Erro.").format(error=e)
            await interaction.followup.send(msg_erro, ephemeral=True)

    # ---------------------------------------------------------
    # COMANDO: /member add
    # ---------------------------------------------------------
    @member_group.command(name="add", description="[ADMIN] Adiciona um novo nerd à lista.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def add(self, interaction: discord.Interaction, nome: str, funcao: str, descricao: str):
        await interaction.response.defer(ephemeral=True)

        if not self.ws:
            erro_msg = self.locales.get('messages', {}).get('spreadsheet_error', "Erro.")
            return await interaction.followup.send(erro_msg)

        await asyncio.to_thread(self.ws.append_row, [nome, funcao, descricao])
        self._cache.append({'MEMBRO': nome, 'FUNCAO': funcao, 'DESCRICAO': descricao})

        msg_sucesso = self.locales.get('messages', {}).get('add_success', "Adicionado.").format(nome=nome, funcao=funcao)
        await interaction.followup.send(msg_sucesso)

    # ---------------------------------------------------------
    # COMANDO: /member remove
    # ---------------------------------------------------------
    @member_group.command(name="remove", description="[ADMIN] Remove um membro da lista.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def remove(self, interaction: discord.Interaction, nome: str):
        await interaction.response.defer(ephemeral=True)

        if not self.ws:
            erro_msg = self.locales.get('messages', {}).get('spreadsheet_error', "Erro.")
            return await interaction.followup.send(erro_msg)

        celula = await asyncio.to_thread(self.ws.find, nome, in_column=1)

        if celula:
            await asyncio.to_thread(self.ws.delete_rows, celula.row)
            self._cache = [r for r in self._cache if str(r.get('MEMBRO')).lower() != nome.lower()]
            
            msg_sucesso = self.locales.get('messages', {}).get('remove_success', "Removido.").format(nome=nome)
            await interaction.followup.send(msg_sucesso)
        else:
            msg_falha = self.locales.get('messages', {}).get('not_found', "Não achado.").format(nome=nome)
            await interaction.followup.send(msg_falha)

    # ---------------------------------------------------------
    # COMANDO: /member edit
    # ---------------------------------------------------------
    @member_group.command(name="edit", description="[ADMIN] Edita os dados de um membro existente.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def edit(self, interaction: discord.Interaction, nome_atual: str, novo_nome: str = None, nova_funcao: str = None, nova_descricao: str = None):
        await interaction.response.defer(ephemeral=True)

        if not self.ws:
            erro_msg = self.locales.get('messages', {}).get('spreadsheet_error', "Erro.")
            return await interaction.followup.send(erro_msg)

        celula = await asyncio.to_thread(self.ws.find, nome_atual, in_column=1)

        if not celula:
            msg_falha = self.locales.get('messages', {}).get('not_found', "Não achado.").format(nome=nome_atual)
            return await interaction.followup.send(msg_falha)

        linha = celula.row
        dados_antigos = next((r for r in self._cache if str(r.get('MEMBRO')).lower() == nome_atual.lower()), {})
        
        nome_final = novo_nome if novo_nome else nome_atual
        funcao_final = nova_funcao if nova_funcao else dados_antigos.get('FUNCAO', 'Sem Função')
        desc_final = nova_descricao if nova_descricao else dados_antigos.get('DESCRICAO', 'Sem descrição.')

        await asyncio.to_thread(self.ws.update, f"A{linha}:C{linha}", [[nome_final, funcao_final, desc_final]])

        for r in self._cache:
            if str(r.get('MEMBRO')).lower() == nome_atual.lower():
                r['MEMBRO'] = nome_final
                r['FUNCAO'] = funcao_final
                r['DESCRICAO'] = desc_final
                break

        msg_sucesso = self.locales.get('messages', {}).get('edit_success', "Atualizado.")
        await interaction.followup.send(msg_sucesso)

    # ---------------------------------------------------------
    # MANIPULADOR DE ERROS
    # ---------------------------------------------------------
    def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.MissingPermissions):
            msg_permissao = self.locales.get('messages', {}).get('no_permission', "Sem acesso.")
            if interaction.response.is_done():
                return interaction.followup.send(msg_permissao, ephemeral=True)
            else:
                return interaction.response.send_message(msg_permissao, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(GerenciadorMembros(bot))
