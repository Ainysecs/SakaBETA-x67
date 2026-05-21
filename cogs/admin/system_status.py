import logging
import discord
import aiohttp
import os
import asyncio
from discord import app_commands
from discord.ext import commands
from pathlib import Path

logger = logging.getLogger('saka.cogs.stats')

# Função de checagem para validar se quem executa é o dono do bot
async def is_bot_owner(interaction: discord.Interaction) -> bool:
    return await interaction.client.is_owner(interaction.user)

class Admin(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.render_key = os.getenv('RENDER_API_KEY')
        self.uptime_key = os.getenv('UPTIMEROBOT_API_KEY')
        self.service_id = os.getenv('RENDER_SERVICE_ID')
        self.role_id = int(os.getenv('ROLE_ID', 0))

        # fazendo o cache da versão na inicialização (evita ler o disco toda hora)
        self.versao = self._carregar_versao()

    def _carregar_versao(self) -> str:
        # lendo de forma síncrona apenas uma vez no boot
        arquivo_versao = Path("version.txt")
        if arquivo_versao.is_file():
            return arquivo_versao.read_text(encoding="utf-8").strip()
        return "V-Desconhecida"

    async def _fetch_render(self, session: aiohttp.ClientSession) -> str:
        if not self.render_key or not self.service_id:
            return "⚪ Esqueci de configurar as chaves... ou você esqueceu de me dar? 💢"

        try:
            headers = {"Authorization": f"Bearer {self.render_key}"}
            # Timeout é essencial para APIs externas não travarem o bot
            async with session.get(f"https://api.render.com/v1/services/{self.service_id}", headers=headers, timeout=10) as r:
                if r.status == 200:
                    data = await r.json()
                    is_suspended = data.get('suspended') not in (None, "not_suspended", "")
                    return "🔴 Suspenso" if is_suspended else "🟢 Rodando Liso"
                return f"🔴 Erro HTTP {r.status}"
        except asyncio.TimeoutError:
            return "⚠️ Timeout (Demorou a responder)"
        except Exception as e:
            logger.error(f"Erro na API Render: {e}")
            return "⚠️ Fora de alcance"

    async def _fetch_uptime(self, session: aiohttp.ClientSession) -> str:
        if not self.uptime_key:
            return "⚪ Esqueci de configurar as chaves... ou você esqueceu de me dar?"

        try:
            payload = {"api_key": self.uptime_key, "format": "json"}
            async with session.post("https://api.uptimerobot.com/v2/getMonitors", data=payload, timeout=10) as u:
                if u.status == 200:
                    data = await u.json()
                    # Prevenção de erro caso a conta não tenha monitores (IndexError)
                    monitors = data.get('monitors', [])
                    if not monitors:
                        return "⚠️ Não encontrei nenhum monitor. Você monitora algo ou só vive no caos?"

                    monitor = monitors[0]
                    # Status 2 = Up, outros = Down/Paused
                    status_up = "🟢 Online" if monitor.get('status') == 2 else "🔴 Offline/Pausado"
                    return f"{status_up} ({monitor.get('friendly_name', 'Sem Nome')})"
                return f"🔴 Erro HTTP {u.status}"
        except asyncio.TimeoutError:
            return "⚠️ Timeout (Demorou a responder)"
        except Exception as e:
            logger.error(f"Erro na API UptimeRobot: {e}")
            return "⚠️ Sem resposta"

    @app_commands.command(name="stats", description="Verifica os sinais vitais do bot e dos servidores")
    @app_commands.check(is_bot_owner)
    @app_commands.guild_only()
    async def stats(self, interaction: discord.Interaction) -> None:
        # Performance: 'any()' para o loop assim que acha o cargo
        if not any(role.id == self.role_id for role in interaction.user.roles):
            await interaction.response.send_message("❌ I-I-Ih! O que você está pensando?! Você não tem permissão para olhar meus sinais vitais! Saia daqui!! 💢😳", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)

        async with aiohttp.ClientSession() as session:
            # Executa as duas requisições ao MESMO TEMPO
            status_render, status_uptime = await asyncio.gather(
                self._fetch_render(session),
                self._fetch_uptime(session)
            )

        # UI
        embed = discord.Embed(
            title="🩺 Relatório de Saúde (estou bem, obrigado por perguntar)",
            color=discord.Color.brand_green(),
            timestamp=discord.utils.utcnow()
        )

        embed.add_field(name="☁️ Render Host", value=status_render, inline=False)
        embed.add_field(name="📡 UptimeRobot", value=status_uptime, inline=False)
        embed.set_footer(text=f"Versão: {self.versao} • Requisitado por {interaction.user.display_name}")

        await interaction.followup.send(embed=embed)
        logger.info(f"Relatório {self.versao} gerado para {interaction.user.name}")

    # Tratamento de erro se um intrometido tentar rodar o comando
    @stats.error
    async def stats_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError):
        if isinstance(error, app_commands.CheckFailure):
            await interaction.response.send_message(
                "I-I-Ih! O que você está pensando?! Isso é estritamente confidencial, você não é o dono da SEO!! 💢😳",
                ephemeral=True
            )

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Admin(bot))
