import discord
from discord.ext import commands

class HelpCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="help", description="Mostra todos os comandos do bot da Saka.", aliases=["ajuda"])
    async def help_command(self, ctx: commands.Context):
        """
        Gera e envia o painel de ajuda.
        """
        
        # 1. Criação do Embed base
        embed = discord.Embed(
            title="🚀 Comandos da Saka",
            description=(
                "Bem-vindo ao painel de controle! Abaixo estão todos os meus comandos.\n\n"
                "> ℹ️ **Nota de Compatibilidade:** Comandos marcados com `⚡` são **Híbridos** "
                "(aceitam tanto o prefixo `!` quanto slash `/`)."
            ),
            color=discord.Color.blurple()
        )

        # 2. Estrutura de Dados (Fácil de exportar/importar para JSON ou YAML depois)
        categorias = {
            "⚙️ Administração (Sistema)": [
                ("`/sync` ⚡", "Sincronização e limpeza do cache de comandos."),
                ("`/reload` ⚡", "Recarrega módulos (Cogs) em tempo de execução."),
                ("`/cogs` ⚡", "Monitoramento e status dos módulos."),
                ("`/stats` ⚡", "Verificação de performance e uptime.")
            ],
            "🛡️ Moderação (Servidor)": [
                ("`/clear`", "Limpeza de histórico de mensagens."),
                ("`/member`", "Gestão de membros (add, remove, edit, list).")
            ],
            "🧩 Extras & Utilidades": [
                ("`/help` ⚡", "Mostra todos os comandos do bot."),
                ("`/support`", "Canal de atendimento (SAC)."),
                ("`/nerdscmd`", "Mural de informações dos Nerds."),
                ("`/btcmd`", "Painel de ferramentas do Brawl Tools."),
                ("`/gcmd`", "Painel de comandos gerais.")
            ],
            "🌐 Área Pública (Comunitários)": [
                ("`/ai`", "Interação com IA (texto e imagem).")
            ]
        }

        # 3. Construção dinâmica dos blocos
        for nome_categoria, lista_comandos in categorias.items():
            linhas = [f"{cmd} - {desc}" for cmd, desc in lista_comandos]
            valor_campo = "\n".join(linhas)
            
            embed.add_field(name=nome_categoria, value=valor_campo, inline=False)

        # 4. Rodapé e Ícone
        icone_bot = self.bot.user.display_avatar.url if self.bot.user.display_avatar else None
        
        embed.set_footer(
            text="Se encontrar comandos duplicados, use /sync limpar.",
            icon_url=icone_bot
        )

        # 5. Envio da Resposta
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot):🥴-
    await bot.add_cog(HelpCog(bot))
