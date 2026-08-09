from __future__ import annotations

import logging
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
import yaml

logger = logging.getLogger(__name__)

CURRENCY_REGION_MAP = {
    "BRL": ("br", "BR"),
    "USD": ("us", "US"),
    "EUR": ("eu", "DE"),
    "GBP": ("uk", "GB"),
}

CURRENCY_SYMBOLS = {
    "BRL": "R$",
    "USD": "US$",
    "EUR": "€",
    "GBP": "£",
}


class GameTracker(commands.Cog):
    """Busca preços de jogos usando a API IsThereAnyDeal (foco em chaves Steam)."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.locale: Dict[str, Any] = {}
        self.session: Optional[aiohttp.ClientSession] = None
        self.api_key: str = os.getenv("ITAD_API_KEY", "")
        if not self.api_key:
            logger.warning("ITAD_API_KEY não definida – o cog não funcionará.")
        self.shops: Dict[str, int] = {}          
        self._cache: Dict[str, Tuple[Any, float]] = {}
        self._cache_ttl = 300                    # 5 minutos
        self._load_locale()

    # ------------------------------------------------------------------
    # Locale
    # ------------------------------------------------------------------
    def _load_locale(self):
        root = Path(__file__).resolve().parent.parent
        path = root / "config" / "locales" / "pt_br" / "general" / "gametracker.yml"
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

    # ------------------------------------------------------------------
    # Gerenciamento do aiohttp e lojas
    # ------------------------------------------------------------------
    async def cog_load(self):
        headers = {"X-API-Key": self.api_key} if self.api_key else {}
        self.session = aiohttp.ClientSession(headers=headers)
        await self._fetch_shops()

    async def cog_unload(self):
        if self.session:
            await self.session.close()

    async def _fetch_shops(self):
        """Obtém a lista de lojas da ITAD e popula self.shops."""
        if not self.session:
            return
        url = "https://api.isthereanydeal.com/v1/shops"
        try:
            async with self.session.get(url) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for shop in data:
                        name = shop["name"].strip().lower()
                        self.shops[name] = shop["id"]
                    logger.info("Lojas carregadas: %d", len(self.shops))
                else:
                    logger.error("Erro ao carregar lojas: HTTP %s", resp.status)
        except Exception as e:
            logger.exception("Falha ao buscar lojas: %s", e)

    # ------------------------------------------------------------------
    # Cache helper
    # ------------------------------------------------------------------
    async def _cached(self, key: str, coro):
        now = datetime.now(timezone.utc).timestamp()
        if key in self._cache:
            data, ts = self._cache[key]
            if now - ts < self._cache_ttl:
                return data
        data = await coro
        self._cache[key] = (data, now)
        return data

    # ------------------------------------------------------------------
    # API ITAD: busca de jogo
    # ------------------------------------------------------------------
    async def _search_game(self, name: str) -> Optional[dict]:
        """Retorna {"id": str, "title": str} ou None se não encontrado."""
        url = "https://api.isthereanydeal.com/v1/games/search"
        params = {"q": name, "limit": 1}
        try:
            async with self.session.get(url, params=params) as resp:
                if resp.status != 200:
                    logger.error("Search falhou: %s", resp.status)
                    return None
                data = await resp.json()
        except Exception as e:
            logger.exception("Erro na busca: %s", e)
            return None

        results = data.get("data", [])
        if results:
            game = results[0]
            return {"id": game["id"], "title": game["title"]}
        return None

    # ------------------------------------------------------------------
    # API ITAD: melhor preço atual (dado o game_id)
    # ------------------------------------------------------------------
    async def _fetch_best_price_by_id(
        self,
        game_id: str,
        currency: str = "BRL",
        store_id: Optional[int] = None,
    ) -> Optional[dict]:
        """Retorna dicionário com price, store, url, currency, drm ou None."""
        region, country = CURRENCY_REGION_MAP.get(currency, ("us", "US"))
        params = {
            "region": region,
            "country": country,
            "drm": "steam",
        }
        if store_id is not None:
            params["shops"] = str(store_id)

        url = f"https://api.isthereanydeal.com/v1/games/{game_id}/prices"
        try:
            async with self.session.get(url, params=params) as resp:
                if resp.status != 200:
                    logger.error("Preço falhou: %s", resp.status)
                    return None
                data = await resp.json()
        except Exception as e:
            logger.exception("Erro ao buscar preços: %s", e)
            return None

        deals = data.get("list", [])
        if not deals:
            return None

        best = None
        for deal in deals:
            price = deal.get("price_new")
            if price is None:
                continue
            if best is None or price < best["price"]:
                best = {
                    "price": price,
                    "store": deal.get("shop", {}).get("name", "Loja"),
                    "url": deal.get("url", f"https://isthereanydeal.com/game/{game_id}/"),
                    "currency": currency,
                    "drm": "Steam",
                }
        return best

    # ------------------------------------------------------------------
    # API ITAD: histórico de preços (dado o game_id)
    # ------------------------------------------------------------------
    async def _fetch_price_history_by_id(
        self,
        game_id: str,
        currency: str = "BRL",
        days: int = 90,
    ) -> Optional[List[dict]]:
        """Retorna lista de {"date": "YYYY-MM-DD", "price": float} ou None."""
        region, country = CURRENCY_REGION_MAP.get(currency, ("us", "US"))
        params = {
            "region": region,
            "country": country,
            "drm": "steam",
            "since": (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d"),
        }
        url = f"https://api.isthereanydeal.com/v1/games/{game_id}/history"
        try:
            async with self.session.get(url, params=params) as resp:
                if resp.status != 200:
                    logger.error("Histórico falhou: %s", resp.status)
                    return None
                data = await resp.json()
        except Exception as e:
            logger.exception("Erro no histórico: %s", e)
            return None

        history_points = data.get("history", [])
        history = []
        for point in history_points:
            date = point.get("date")
            price = point.get("price")
            if date and price is not None:
                history.append({"date": date, "price": float(price)})
        history.sort(key=lambda x: x["date"])
        return history

    # ------------------------------------------------------------------
    # Validações
    # ------------------------------------------------------------------
    def _validate_currency(self, currency: str) -> Optional[str]:
        curr = currency.upper().strip()
        return curr if curr in CURRENCY_REGION_MAP else None

    def _validate_store(self, store: str) -> Optional[int]:
        """Retorna o shop_id da ITAD correspondente ao nome informado."""
        name = store.lower().strip()
        return self.shops.get(name)

    # ------------------------------------------------------------------
    # Grupo de comandos híbrido
    # ------------------------------------------------------------------
    @commands.hybrid_group(name="deals", fallback="preco")
    async def deals(self, ctx: commands.Context):
        """Grupo principal – use /deals preco ou /deals historico."""
        if ctx.invoked_subcommand is None:
            await ctx.send_help(ctx.command)

    # ------------------------------------------------------------------
    # Subcomando: preco
    # ------------------------------------------------------------------
    @deals.command(name="preco", description="Melhor preço atual de um jogo (somente chaves Steam)")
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
        jogo = jogo.strip()
        if not jogo:
            await ctx.send(self._text("errors.invalid_query"))
            return

        currency = self._validate_currency(moeda)
        if not currency:
            await ctx.send(self._text("errors.unsupported_currency"))
            return

        store_id = None
        if loja:
            store_id = self._validate_store(loja)
            if store_id is None:
                await ctx.send(self._text("errors.unsupported_store"))
                return

        await ctx.defer()

        # 1. Buscar o jogo
        cache_key = f"search:{jogo}:{currency}"
        game = await self._cached(cache_key, self._search_game(jogo))
        if game is None:
            await ctx.send(self._text("errors.not_found"))
            return

        # 2. Obter melhor preço
        deal = await self._fetch_best_price_by_id(game["id"], currency, store_id)
        if deal is None:
            await ctx.send(self._text("errors.api_error"))
            return

        # 3. Montar embed
        symbol = CURRENCY_SYMBOLS.get(currency, currency)
        price_str = f"{symbol} {deal['price']:.2f}"
        store = deal.get("store", "Desconhecida")
        url = deal.get("url", "")

        embed = discord.Embed(
            title=self._text("success.preco_header", game=game["title"]),
            color=discord.Color.blue(),
            timestamp=datetime.now(timezone.utc)
        )
        desc = f"**{self._text('success.current_price')}:** {price_str}"
        desc += f" | **{self._text('success.store')}:** {store}"
        if url:
            desc += f" | [🔗 {self._text('success.link')}]({url})"
        embed.description = desc

        filtro_moeda = f"{self._text('success.currency_label')}: {currency}"
        filtro_loja = f"{self._text('success.store_filter')}: {loja if loja else self._text('success.all_stores')}"
        embed.add_field(name="🔍 Filtros", value=f"{filtro_moeda}\n{filtro_loja}", inline=False)

        embed.set_footer(text=self._text("success.footer", timestamp=datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M")))
        await ctx.send(embed=embed)

    # ------------------------------------------------------------------
    # Subcomando: historico
    # ------------------------------------------------------------------
    @deals.command(name="historico", description="Histórico de preços (somente chaves Steam)")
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

        # 1. Buscar o jogo
        cache_key = f"search:{jogo}:{currency}"
        game = await self._cached(cache_key, self._search_game(jogo))
        if game is None:
            await ctx.send(self._text("errors.not_found"))
            return

        # 2. Obter histórico
        history = await self._fetch_price_history_by_id(game["id"], currency, dias)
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
        symbol = CURRENCY_SYMBOLS.get(currency, currency)

        embed = discord.Embed(
            title=self._text("success.historico_header", game=game["title"]),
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
                    self._text("success.history_point", date=dt, price=f"{symbol} {p['price']:.2f}", store="Steam (menor geral)")
                )
            embed.add_field(name="📆 Últimas variações", value="\n".join(pontos), inline=False)

        embed.set_footer(text=self._text("success.footer", timestamp=datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M")))
        await ctx.send(embed=embed)

    # ------------------------------------------------------------------
    # Tratamento de erro
    # ------------------------------------------------------------------
    @deals.error
    async def deals_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(self._text("errors.invalid_query"))
        else:
            logger.exception("Erro no comando deals")
            await ctx.send(self._text("errors.api_error"))

    @preco.error
    async def preco_error(self, ctx, error):
        await self.deals_error(ctx, error)

    @historico.error
    async def historico_error(self, ctx, error):
        await self.deals_error(ctx, error)


async def setup(bot: commands.Bot):
    await bot.add_cog(GameTracker(bot))
