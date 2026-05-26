import os
import json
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

        # LINK DO MASCOTE
        self.mascote_url = "https://i.pinimg.com/736x/30/e1/1c/30e11c78a6661cd42dd1f5390aa4bbd3.jpg"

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
            return {"messages": {}}

    async def cog_load(self):
        """Roda automaticamente quando o módulo liga, em background."""
        try:
            # -------------------------------------------------------------
            # LENDO CREDENCIAIS DA VARIÁVEL DE AMBIENTE
            # -------------------------------------------------------------
            google_creds_json = os.environ.get("GOOGLE_CREDENTIALS")

            if not google_creds_json:
                print("[SISTEMA MEMBERS ERRO] A variável GOOGLE_CREDENTIALS não foi encontrada no ambiente!")
                return

            # Converte a string JSON de volta para um dicionário Python
            credenciais_dict = json.loads(google_creds_json)

            # Autentica usando o dicionário em vez do arquivo
            self.gc = await asyncio.to_thread(gspread.service_account_from_dict, credenciais_dict)
            self.sh = await asyncio.to_thread(self.gc.open, 'NerdsSEDEXO')
            self.ws = await asyncio.to_thread(self.sh.worksheet, 'Membros')

            await self._atualizar_cache()
            print("[SISTEMA MEMBERS] Conexão com Google Sheets estabelecida e cache alimentado!")
        except Exception as e:
            print(f"[SISTEMA MEMBERS ERRO] Falha crítica ao iniciar conexão: {e}")

    async def _atualizar_cache(self):
        """Baixa os dados mais recentes da planilha para a memória (Full Sync)."""
        if self.ws:
            self._cache = await asyncio.to_thread(
                self.ws.get_all_records, 
                expected_headers=['MEMBRO', 'FUNCAO', 'DESCRICAO']
            )
            self._cache_carregado = True

    # Somente quem tem "Gerenciar Servidor" vê os comandos
    member_group = app_commands.Group(
        name="member", 
        description="Gerenciamento da Elite SEDEXO.",
        default_permissions=discord.Permissions(manage_guild=True)
    )

    # ---------------------------------------------------------
    # COMANDO: /member list (MURAL PÚBLICO)
    # ---------------------------------------------------------
    @member_group.command(name="list", description="[ADMIN] Exibe o mural oficial de membros para o canal.")
    async def list(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=False)

        if not self.ws:
            return await interaction.followup.send("❌ Erro de conexão com a planilha.", ephemeral=True)

        try:
            if not self._cache_carregado or not self._cache:
                await self._atualizar_cache()

            registros = self._cache
            if not registros:
                return await interaction.followup.send("🌵 A lista está vazia.")

            # Agrupamento por Função
            categorias = {}
            for linha in registros:
                nome = linha.get('MEMBRO', 'Desconhecido')
                funcao = linha.get('FUNCAO', 'Sem Função')
                desc = linha.get('DESCRICAO', '...')

                if funcao not in categorias: categorias[funcao] = []
                categorias[funcao].append(f"**{nome}**\n*{desc}*")

            embeds = []
            titulo = self.locales.get('messages', {}).get('list_title', "🤓 Os Nerds do Grupo")

            current_embed = discord.Embed(title=titulo, color=0x2b2d31)
            current_embed.set_thumbnail(url=self.mascote_url)

            field_count = 0
            for funcao, membros in categorias.items():
                if field_count >= 4:
                    embeds.append(current_embed)
                    current_embed = discord.Embed(title=f"{titulo} (Continuação)", color=0x2b2d31)
                    current_embed.set_thumbnail(url=self.mascote_url)
                    field_count = 0

                current_embed.add_field(name=funcao, value="\n\n".join(membros), inline=True)
                field_count += 1

            embeds.append(current_embed)

            for i, emb in enumerate(embeds):
                emb.set_footer(text=f"Página {i+1}/{len(embeds)} • SAKAnagem Enterprise • 2026")

            view = PaginatorView(embeds)
            await interaction.followup.send(embed=embeds[0], view=view)

        except Exception as e:
            await interaction.followup.send(f"⚠️ Erro ao gerar lista: {e}", ephemeral=True)

    # ---------------------------------------------------------
    # COMANDOS DE MANUTENÇÃO (PRIVADOS/EPHEMERAL)
    # ---------------------------------------------------------
    @member_group.command(name="add", description="[ADMIN] Adiciona um novo membro.")
    async def add(self, interaction: discord.Interaction, nome: str, funcao: str, descricao: str):
        await interaction.response.defer(ephemeral=True)

        try:
            # 1. Tenta escrever no Google (Pulando colunas mescladas)
            linha_insercao = [nome, funcao, "", "", "", "", "", descricao]
            await asyncio.to_thread(self.ws.append_row, linha_insercao)
            
            # 2. Atualização de Memória Otimista (só roda se o Google aceitar)
            novo_registro = {'MEMBRO': nome, 'FUNCAO': funcao, 'DESCRICAO': descricao}
            self._cache.append(novo_registro)
            self._cache_carregado = True
            
            # 3. Força uma sincronização completa em background
            asyncio.create_task(self._atualizar_cache())

            await interaction.followup.send(f"✅ **{nome}** foi enviado para o Mural da Vergonha.")
            
        except Exception as e:
            # Captura a mensagem de erro do Google e transforma em string
            erro_msg = str(e).lower()
            
            # O Google retorna códigos de erro específicos ou palavras-chave quando a validação bloqueia
            if "validation" in erro_msg or "violates" in erro_msg or "400" in erro_msg:
                await interaction.followup.send("🚨 **Acesso Negado!** A planilha rejeitou a entrada. Provavelmente o limite máximo de membros foi atingido. Demita alguém antes de tentar novamente!")
            else:
                # Se for outro tipo de erro (ex: sem internet), ele mostra o erro real
                await interaction.followup.send(f"❌ Ocorreu um erro inesperado ao conectar com a planilha: `{e}`")

    @member_group.command(name="remove", description="[ADMIN] Remove um membro.")
    async def remove(self, interaction: discord.Interaction, nome: str):
        await interaction.response.defer(ephemeral=True)
        
        celula = await asyncio.to_thread(self.ws.find, nome, in_column=1)
        if celula:
            # 1. Deleta do Google Sheets
            await asyncio.to_thread(self.ws.delete_rows, celula.row)
            
            # 2. Invalidação Otimista de Cache (Apaga da memória na hora)
            self._cache = [r for r in self._cache if str(r.get('MEMBRO')).lower() != nome.lower()]
            
            # 3. Força uma sincronização em background
            asyncio.create_task(self._atualizar_cache())
            
            await interaction.followup.send(f"🗑️ **{nome}** removido com sucesso e cache limpo.")
        else:
            await interaction.followup.send("❌ Membro não encontrado.")

    @member_group.command(name="edit", description="[ADMIN] Edita um membro.")
    async def edit(self, interaction: discord.Interaction, nome_atual: str, novo_nome: str = None, nova_funcao: str = None, nova_descricao: str = None):
        await interaction.response.defer(ephemeral=True)
        
        celula = await asyncio.to_thread(self.ws.find, nome_atual, in_column=1)
        if not celula: return await interaction.followup.send("❌ Não achei esse nerd.")

        # Busca dados antigos na memória
        old = next((r for r in self._cache if str(r.get('MEMBRO')).lower() == nome_atual.lower()), {})

        final_n = novo_nome or nome_atual
        final_f = nova_funcao or old.get('FUNCAO', '')
        final_d = nova_descricao or old.get('DESCRICAO', '')

        # 1. Atualiza no Google (Respeitando as colunas exatas)
        await asyncio.to_thread(self.ws.update, f"A{celula.row}", [[final_n]])
        await asyncio.to_thread(self.ws.update, f"B{celula.row}", [[final_f]])
        await asyncio.to_thread(self.ws.update, f"H{celula.row}", [[final_d]])

        # 2. Atualização Otimista de Cache
        for r in self._cache:
            if str(r.get('MEMBRO')).lower() == nome_atual.lower():
                r['MEMBRO'] = final_n
                r['FUNCAO'] = final_f
                r['DESCRICAO'] = final_d
                break

        # 3. Força sincronização em background
        asyncio.create_task(self._atualizar_cache())

        await interaction.followup.send(f"📝 Dados de **{nome_atual}** atualizados no cache e na nuvem.")

async def setup(bot: commands.Bot):
    await bot.add_cog(GerenciadorMembros(bot))
