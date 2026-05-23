import discord
from discord import app_commands
from discord.ext import commands
import gspread

class GerenciadorMembros(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # Função "motor" que conecta na planilha.
    # Ela roda toda vez para garantir que não vai desconectar por inatividade.
    def conectar_planilha(self):
        gc = gspread.service_account(filename='credenciais.json')
        sh = gc.open('NerdsSEDEXO')
        return sh.worksheet('Membros') # Nome da aba na planilha

    # grupo principal /member
    member_group = app_commands.Group(name="member", description="Comandos restritos para gerenciar a elite da SEO.")

    # ---------------------------------------------------------
    # COMANDO: /member list
    # ---------------------------------------------------------
    @member_group.command(name="list", description="Exibe a tabela oficial de membros.")
    async def list(self, interaction: discord.Interaction):
        # O defer() avisa o Discord que o bot está "pensando" (evita erro de timeout)
        await interaction.response.defer()

        try:
            ws = self.conectar_planilha()
            registros = ws.get_all_records() # Retorna uma lista de dicionários

            # Agrupando os membros por Função (Categoria)
            categorias = {}
            for linha in registros:
                # Usa os nomes EXATOS das colunas da primeira linha da sua planilha
                nome = linha.get('MEMBRO', 'Desconhecido')
                funcao = linha.get('FUNCAO', 'Sem Função')
                desc = linha.get('DESCRICAO', 'Sem descrição.')

                if funcao not in categorias:
                    categorias[funcao] = []

                # Formato visual de cada membro no Embed
                categorias[funcao].append(f"**{nome}**\n*{desc}*")

            # Embed com a personalidade da Saka
            embed = discord.Embed(
                title="☝️🤓 Os Nerds do Grupo",
                description="Tabela oficial de membros e suas respectivas ocupações.",
                color=0x2b2d31
            )
            embed.set_footer(text="SAKAnagem Enterprise • 2026")

            # Adicionando cada categoria como um "Field" no Embed
            for funcao, membros_lista in categorias.items():
                # O "\n\n".join junta os membros dando um espaço bonito entre eles
                embed.add_field(name=funcao, value="\n\n".join(membros_lista), inline=True)

            await interaction.followup.send(embed=embed)

        except Exception as e:
            await interaction.followup.send(f"Aff, o Google Sheets engasgou! Tente de novo daqui a pouco. (Erro: `{e}`)", ephemeral=True)

    # ---------------------------------------------------------
    # COMANDO: /member add
    # ---------------------------------------------------------
    @member_group.command(name="add", description="Adiciona um novo nerd à lista.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def add(self, interaction: discord.Interaction, nome: str, funcao: str, descricao: str):
        await interaction.response.defer(ephemeral=True)

        ws = self.conectar_planilha()
        ws.append_row([nome, funcao, descricao])

        await interaction.followup.send(f"Tsc... Certo, adicionei o **{nome}** como **{funcao}**. Tente não estragar a lista.")

    # ---------------------------------------------------------
    # COMANDO: /member remove
    # ---------------------------------------------------------
    @member_group.command(name="remove", description="Remove um membro da lista.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def remove(self, interaction: discord.Interaction, nome: str):
        await interaction.response.defer(ephemeral=True)

        ws = self.conectar_planilha()
        # Busca o nome na Coluna 1 (A)
        celula = ws.find(nome, in_column=1)

        if celula:
            ws.delete_rows(celula.row)
            await interaction.followup.send(f"Pronto. Removi o **{nome}**. Ele era inútil mesmo.")
        else:
            await interaction.followup.send(f"Você é cego? Não achei nenhum **{nome}** na lista.")

    # ---------------------------------------------------------
    # COMANDO: /member edit
    # ---------------------------------------------------------
    @member_group.command(name="edit", description="Edita os dados de um membro existente.")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def edit(self, interaction: discord.Interaction, nome_atual: str, novo_nome: str = None, nova_funcao: str = None, nova_descricao: str = None):
        await interaction.response.defer(ephemeral=True)

        ws = self.conectar_planilha()
        celula = ws.find(nome_atual, in_column=1)

        if not celula:
            return await interaction.followup.send(f"Não existe nenhum **{nome_atual}** aqui. Você me fez perder tempo.")

        linha = celula.row
        atualizou_algo = False

        # Atualiza apenas os campos que você preenche no comando
        if novo_nome:
            ws.update_cell(linha, 1, novo_nome)
            atualizou_algo = True
        if nova_funcao:
            ws.update_cell(linha, 2, nova_funcao)
            atualizou_algo = True
        if nova_descricao:
            ws.update_cell(linha, 3, nova_descricao)
            atualizou_algo = True

        if atualizou_algo:
            await interaction.followup.send(f"Dados atualizados. Menos um erro nessa sua planilha amadora.")
        else:
            await interaction.followup.send("Você chamou o comando de editar mas não me deu nenhum dado novo. Que perda de tempo.")

    # ---------------------------------------------------------
    # TRATAMENTO DE ERROS (Permissão negada)
    # ---------------------------------------------------------
    def cog_app_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.MissingPermissions):
            # A bronca da Saka
            return interaction.response.send_message("Você acha mesmo que tem autoridade para mexer na lista da elite? Volte pro seu nível, plebeu.", ephemeral=True)

async def setup(bot):
    await bot.add_cog(GerenciadorMembros(bot))
