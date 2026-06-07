import logging
import discord
import os
import asyncio
from discord import app_commands
from discord.ext import commands

logger = logging.getLogger('saka.cogs.stats')

class AdminStats(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.render_key = os.getenv('RENDER_API_KEY')
        self.uptime_key = os.getenv('UPTIMEROBOT_API_KEY')
        self.service_id = os.getenv('RENDER_SERVICE_ID')

    def _get_msg(self, path: str, default: str) -> str:
        idioma = getattr(self.bot, 'idioma_base', 'pt_br')
        caminho_completo = f"locales.{idioma}.admin.system_status.{path}"
        return str(self.bot.config.get(caminho_completo, default))

    async def _fetch_render(self) -> str:
        if not self.render_key or not self.service_id:
            return self._get_msg("responses.sem_chaves", "⚠️ Sem chaves da API")

        session = getattr(self.bot, 'web_session', None)
        if not session:
            return self._get_msg("responses.fora_alcance", "❌ Sessão Web Offline")

        try:
            headers = {"Authorization": f"Bearer {self.render_key}"}
            async with session.get(f"https://api.render.com/v1/services/{self.service_id}", headers=headers, timeout=10) as r:
                if r.status == 200:
                    data = await r.json()
                    is_suspended = data.get('suspended') not in (None, "not_suspended", "")
                    
                    if is_suspended:
                        return self._get_msg("responses.render_suspenso", "⏸️ Suspenso")
                    return self._get_msg("responses.render_ok", "✅ Online")
                    
                return f'{self._get_msg("responses.http_error", "❌ Erro HTTP")}: {r.status}'
                
        except asyncio.TimeoutError:
            return self._get_msg("responses.timeout", "⏳ Timeout")
        except Exception as e:
            logger.error(f"Erro na API Render: {e}")
            return self._get_msg("responses.fora_alcance", "❌ Inacessível")

    async def _fetch_uptime(self) -> str:
        if not self.uptime_key:
            return self._get_msg("responses.sem_chaves", "⚠️ Sem chaves da API")

        session = getattr(self.bot, 'web_session', None)
        if not session:
            return self._get_msg("responses.fora_alcance", "❌ Sessão Web Offline")

        try:
            payload = {"api_key": self.uptime_key, "format": "json"}
            async with session.post("https://api.uptimerobot.com/v2/getMonitors", data=payload, timeout=10) as u:
                if u.status == 200:
                    data = await u.json()
                    monitors = data.get('monitors', [])
                    if not monitors:
                        return self._get_msg("responses.sem_monitores", "⚠️ Sem monitores")

                    monitor = monitors[0]
                    status_chave = "responses.uptime_online" if monitor.get('status') == 2 else "responses.uptime_offline"
                    status_localizado = self._get_msg(status_chave, "✅ Online" if monitor.get('status') == 2 else "❌ Offline")

                    return f"{status_localizado} ({monitor.get('friendly_name', 'Sem Nome')})"
                    
                return f'{self._get_msg("responses.http_error", "❌ Erro HTTP")}: {u.status}'
                
        except asyncio.TimeoutError:
            return self._get_msg("responses.timeout", "⏳ Timeout")
        except Exception as e:
            logger.error(f"Erro na API UptimeRobot: {e}")
            return self._get_msg("responses.fora_alcance", "❌ Inacessível")

    @commands.hybrid_command(name="stats", hidden=True, description="[DEV] Verifica os sinais vitais da Saka e dos servidores.")
    @app_commands.default_permissions(administrator=True)
    @commands.is_owner()
    @commands.guild_only()
    async def stats(self, ctx: commands.Context) -> None:
        await ctx.defer(ephemeral=True)

        status_render, status_uptime = await asyncio.gather(
            self._fetch_render(),
            self._fetch_uptime()
        )

        ping = round(self.bot.latency * 1000)
        cogs_count = len(self.bot.cogs)
        guilds_count = len(self.bot.guilds)
        users_count = sum(g.member_count for g in self.bot.guilds if g.member_count)
        
        versao = getattr(self.bot, 'versao', 'vDesconhecida')
        idioma = getattr(self.bot, 'idioma_base', 'pt_br')

        # ---------------------------------------------------------
        #                  MONTAGEM DO EMBED
        # ---------------------------------------------------------
        embed = discord.Embed(
            title=self._get_msg("embed.title", "🩺 Relatório de Saúde do Sistema"),
            description=self._get_msg("embed.desc", "Estou viva. 🙄"),
            color=discord.Color.brand_green(),
            timestamp=discord.utils.utcnow()
        )

        lbl_v = self._get_msg("embed.labels.version", "Versão")
        lbl_l = self._get_msg("embed.labels.lang", "Idioma")
        lbl_c = self._get_msg("embed.labels.cogs", "Módulos Ativos")
        lbl_p = self._get_msg("embed.labels.ping", "Latência")
        lbl_g = self._get_msg("embed.labels.guilds", "Servidores")
        lbl_u = self._get_msg("embed.labels.users", "Plebeus")

        val_identity = f"**{lbl_v}:** `{versao}`\n**{lbl_l}:** `{idioma.upper()}`\n**{lbl_c}:** `{cogs_count}`"
        val_stats = f"**{lbl_p}:** `{ping}ms`\n**{lbl_g}:** `{guilds_count}`\n**{lbl_u}:** `{users_count:,}`".replace(",", ".")

        embed.add_field(name=self._get_msg("embed.fields.identity", "🤖 Identidade"), value=val_identity, inline=True)
        embed.add_field(name=self._get_msg("embed.fields.stats", "📈 Estatísticas"), value=val_stats, inline=True)
        embed.add_field(name="\u200b", value="\u200b", inline=False) 
        embed.add_field(name=self._get_msg("embed.fields.render", "☁️ Render Host"), value=f"> {status_render}", inline=True)
        embed.add_field(name=self._get_msg("embed.fields.uptime", "📡 UptimeRobot"), value=f"> {status_uptime}", inline=True)

        footer_text = self._get_msg("embed.footer", "Requisitado por {user}").replace("{user}", ctx.author.display_name)
        embed.set_footer(text=footer_text, icon_url=ctx.author.display_avatar.url if ctx.author.display_avatar else None)

        await ctx.send(embed=embed, ephemeral=True)
        logger.info(f"Relatório {versao} gerado para {ctx.author.name}")

    @stats.error
    async def stats_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.NotOwner):
            err_msg = self._get_msg("errors.not_owner", "❌ Acesso Negado.")
            
            if ctx.interaction and ctx.interaction.response.is_done():
                await ctx.interaction.followup.send(err_msg, ephemeral=True)
            else:
                await ctx.send(err_msg, ephemeral=True)
        else:
            logger.error(f"Erro inesperado no /stats: {error}", exc_info=True)

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AdminStats(bot))
