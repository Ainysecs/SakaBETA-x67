from __future__ import annotations

import logging
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
import yaml

logger = logging.getLogger(__name__)
SUPPORTED_CURRENCIES = {
    "BRL": "R$",
    "USD": "US$",
    "EUR": "€",
    "GBP": "£",
}
KNOWN_STORES = [
    "steam", "nuuvem", "greenmangaming", "humblebundle", "fanatical",
    "gamersgate", "indiegala", "2game", "gamesplanet", "voidu"
]

class GGDeals(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.locale: Dict[str, Any] = {}
        self.session: Optional[aiohttp.ClientSession] = None
        self._load_locale()

    def _load_locale(self):
        root = Path(__file__).resolve().parent.parent
        path = root / "config" / "locales" / "pt_br" / "general" / "ggdeals.yml"
        try:
            with open(path, encoding="utf-8") as f:
                self.locale = yaml.safe_load(f)
        except Exception as e:
            logger.error("Falha ao carregar locale: %s", e)

    def _text(self, key: str, **kwargs: Any) -> str:
        parts = key.split(".")
        value = self.locale
        for part in parts:
            try:
                value = value[part]
            except (KeyError, TypeError):
                return key
        return value.format(**kwargs) if isinstance(value, str) else str(value)

    async def cog_load(self):
        self.session = aiohttp.ClientSession()

    async def cog_unload(self):
        if self.session:
            await self.session.close()

    # ------------------------------------------------------------------
    # Função simulada
    # ------------------------------------------------------------------
    async def _fetch_best_price(
        self, game: str, currency: str = "BRL", store: Optional[str] = None
    ) -> Optional[dict]:
        """
        Retorna melhor preço atual:
        {
            "price": float,
            "store": str,
            "url": str,
            "currency": str,
            "drm": "Steam"  # opcional
        }
        ou None se erro.
        """
        # TODO: Integrar com API real do GG.deals
        # Exemplo fictício:
        return {
            "price": 29.99,
            "store": "Steam",
            "url": "https://store.steampowered.com/app/123",
            "currency": "BRL",
            "drm": "Steam"
        }

    async def _fetch_price_history(
        self, game: str, currency: str = "BRL", days: int = 90
    ) -> Optional[List[dict]]:
        """
        Retorna histórico de preços:
        [
            {"date": "2026-07-01", "price": 49.99, "store": "Steam"},
            ...
        ]
        """
        # TODO: Integrar
        # Simulação: uma entrada por semana
        history = []
        base = datetime.now(timezone.utc)
        for i in range(days // 7):
            d = base - timedelta(weeks=i)
            history.append({
                "date": d.strftime("%Y-%m-%d"),
                "price": 29.99 + i * 2.5,
                "store": "Steam"
            })
        return sorted(history, key=lambda x: x["date"])

    # ------------------------------------------------------------------
    # Validação de parâmetros
    # ------------------------------------------------------------------
    def _validate_currency(self, currency: str) -> Optional[str]:
        curr = currency.upper().strip()
        return curr if curr in SUPPORTED_CURRENCIES else None

    def _validate_store(self, store: str) -> Optional[str]:
        s = store.lower().strip()
        return s if s in KNOWN_STORES else None

    # ------------------------------------------------------------------
    # Grupo de comandos híbrido
    # ------------------------------------------------------------------
    @commands.hybrid_group(name="ggdeals", fallback="preco")
    async def ggdeals(self, ctx: commands.Context):
        """Grupo principal – use /ggdeals preco ou /ggdeals historico."""
        if ctx.invoked_subcommand is None:
            await ctx.send_help(ctx.command)

    # ------------------------------------------------------------------
    # Subcomando: preco
    # ------------------------------------------------------------------
    @ggdeals.command(name="preco", description="Melhor preço atual de um jogo")
    @app_commands.describe(
        jogo="Nome do jogo",
        moeda="Código da moeda (BRL, USD, EUR, GBP) – padrão BRL",
        loja="Filtrar por loja (ex: steam, nuuvem) – opcional"
    )
    async def preco(
        self,
        ctx: commands.Context,
        *,
        jogo: str,
        moeda: Optional[str] = "BRL",
        loja: Optional[str] = None
    ):
        """Exibe a melhor oferta atual."""
        jogo = jogo.strip()
        if not jogo:
            await ctx.send(self._text("errors.invalid_query"))
            return

        # Valida moeda
        currency = self._validate_currency(moeda)
        if not currency:
            await ctx.send(self._text("errors.unsupported_currency"))
            return

        # Valida loja, se fornecida
        store_filter = None
        if loja:
            store_filter = self._validate_store(loja)
            if not store_filter:
                await ctx.send(self._text("errors.unsupported_store"))
                return

        await ctx.defer()

        # Busca dados
        deal = await self._fetch_best_price(jogo, currency, store_filter)
        if deal is None:
            await ctx.send(self._text("errors.api_error"))
            return

        if not deal:
            await ctx.send(self._text("success.no_offers"))
            return

        # Monta embed
        symbol = SUPPORTED_CURRENCIES.get(currency, currency)
        price_str = f"{symbol} {deal['price']:.2f}"
        store = deal.get("store", "Desconhecida")
        url = deal.get("url", "")

        embed = discord.Embed(
            title=self._text("success.preco_header", game=jogo),
            color=discord.Color.blue(),
            timestamp=datetime.now(timezone.utc)
        )
        desc = f"**{self._text('success.current_price')}:** {price_str}"
        desc += f" | **{self._text('success.store')}:** {store}"
        if url:
            desc += f" | [🔗 {self._text('success.link')}]({url})"
        embed.description = desc

        # Filtros ativos
        filtro_moeda = f"{self._text('success.currency_label')}: {currency}"
        filtro_loja = f"{self._text('success.store_filter')}: {store_filter if store_filter else self._text('success.all_stores')}"
        embed.add_field(name="🔍 Filtros", value=f"{filtro_moeda}\n{filtro_loja}", inline=False)

        embed.set_footer(text=self._text("success.footer", timestamp=datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M")))
        await ctx.send(embed=embed)

    # ------------------------------------------------------------------
    # Subcomando: historico
    # ------------------------------------------------------------------
    @ggdeals.command(name="historico", description="Histórico de preços do jogo")
    @app_commands.describe(
        jogo="Nome do jogo",
        moeda="Código da moeda – padrão BRL",
        dias="Período em dias (máx. 365) – padrão 90"
    )
    async def historico(
        self,
        ctx: commands.Context,
        *,
        jogo: str,
        moeda: Optional[str] = "BRL",
        dias: Optional[int] = 90
    ):
        """Mostra o histórico de preços (mínimo, máximo, últimos pontos)."""
        jogo = jogo.strip()
        if not jogo:
            await ctx.send(self._text("errors.invalid_query"))
            return

        currency = self._validate_currency(moeda)
        if not currency:
            await ctx.send(self._text("errors.unsupported_currency"))
            return

        dias = min(max(dias, 1), 365)

        await ctx.defer()

        history = await self._fetch_price_history(jogo, currency, dias)
        if history is None:
            await ctx.send(self._text("errors.api_error"))
            return
        if not history:
            await ctx.send(self._text("errors.no_history"))
            return

        prices = [p["price"] for p in history]
        min_price = min(prices)
        max_price = max(prices)
        avg_price = sum(prices) / len(prices)
        symbol = SUPPORTED_CURRENCIES.get(currency, currency)

        embed = discord.Embed(
            title=self._text("success.historico_header", game=jogo),
            color=discord.Color.purple(),
            timestamp=datetime.now(timezone.utc)
        )
        stats = (
            f"📉 **{self._text('success.lowest_ever')}:** {symbol} {min_price:.2f}\n"
            f"📈 **{self._text('success.highest')}:** {symbol} {max_price:.2f}\n"
            f"📊 **{self._text('success.average')}:** {symbol} {avg_price:.2f}"
        )
        embed.add_field(name="📅 Estatísticas", value=stats, inline=False)

        recent = history[-5:]
        if recent:
            pontos = []
            date_fmt = self._text("success.date_format")
            for p in recent:
                dt = datetime.strptime(p["date"], "%Y-%m-%d").strftime(date_fmt)
                pontos.append(
                    self._text("success.history_point", date=dt, price=f"{symbol} {p['price']:.2f}", store=p.get("store", "?"))
                )
            embed.add_field(name="📆 Últimas variações", value="\n".join(pontos), inline=False)

        embed.set_footer(text=self._text("success.footer", timestamp=datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M")))
        await ctx.send(embed=embed)

    # ------------------------------------------------------------------
    # Tratamento de erro do grupo (fallback)
    # ------------------------------------------------------------------
    @ggdeals.error
    async def ggdeals_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(self._text("errors.invalid_query"))
        else:
            logger.exception("Erro no comando ggdeals")
            await ctx.send(self._text("errors.api_error"))

    @preco.error
    async def preco_error(self, ctx, error):
        await self.ggdeals_error(ctx, error)

    @historico.error
    async def historico_error(self, ctx, error):
        await self.ggdeals_error(ctx, error)


async def setup(bot: commands.Bot):
    await bot.add_cog(GGDeals(bot))
