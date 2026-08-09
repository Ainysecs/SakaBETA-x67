import asyncio
import logging
import os
from pathlib import Path
from typing import Optional
import aiohttp
import discord
import yaml
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)

API_BASE = "https://www.gg.deals/api/v1"
USER_AGENT = "GGDealsDiscordBot/4.0"
TIMEOUT = aiohttp.ClientTimeout(total=15)

CURRENCIES = ["USD", "EUR", "GBP", "BRL", "CAD", "AUD", "JPY", "INR"]
CURRENCY_CHOICES = [app_commands.Choice(name=c, value=c) for c in CURRENCIES]

DEFAULT_LOCALE_PATH = Path("config/locales/pt_br/general/ggdeals.yml")

FALLBACK_LOCALE = {
    "search": {
        "title": 'Results for "{query}"',
        "description": "Select a game below to see prices.",
        "no_results": "No games found.",
        "no_results_description": "No results for `{query}`.",
        "field_name": "{index}. {title}",
        "field_value": "ID: `{game_id}` — Best deal: {price}",
        "select_placeholder": "Choose a game to see details...",
        "no_price": "N/A",
    },
    "errors": {
        "title": "Error",
        "api_error": "Could not fetch prices.\n`{error}`",
        "search_error": "Search error",
        "connection_error": "Connection error: {error}",
        "status_error": "API returned status {status}",
        "game_not_found": "Game with ID {game_id} not found.",
    },
    "prices": {
        "title": "Prices",
        "best_price": "Best Current Price",
        "historical_low": "Historical Low",
        "stores": "Stores",
        "release_date": "Release Date",
        "footer": "Data from GG.deals",
        "store_format": "**{store}**{drm}: {price}",
    },
    "misc": {
        "unknown_game": "Unknown Game",
        "unknown_store": "Unknown",
    },
}


class GameSelect(discord.ui.Select):
    """Dropdown para selecionar um jogo dos resultados."""

    def __init__(self, games: list[dict], cog: "GGDeals", currency: str):
        self.games = games
        self.cog = cog
        self.currency = currency
        loc = cog.locale["search"]

        options = []
        for game in games[:5]:
            title = game.get("title", cog.locale["misc"]["unknown_game"])
            label = title[:100]
            price_info = game.get("bestDeal")
            price_str = cog.locale["search"].get("no_price", "N/A")
            if price_info and "price" in price_info:
                amount = price_info["price"].get("amount")
                curr = price_info["price"].get("currency", currency)
                if amount is not None:
                    price_str = f"{amount:.2f} {curr}"
            description = f"ID: {game['id']} — {price_str}"[:100]
            options.append(
                discord.SelectOption(label=label, value=str(game["id"]), description=description)
            )

        super().__init__(
            placeholder=loc["select_placeholder"],
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=False)
        game_id = int(self.values[0])
        try:
            prices = await self.cog._get_game_prices(game_id, self.currency)
        except Exception as e:
            log.exception("Erro ao obter preços do jogo %s", game_id)
            err = self.cog.locale["errors"]
            embed = discord.Embed(
                title=err["title"],
                description=err["api_error"].format(error=e),
                color=discord.Color.red(),
            )
            await interaction.edit_original_response(embed=embed, view=None)
            return

        game = next((g for g in self.games if g["id"] == game_id), None)
        embed = self.cog._build_price_embed(game, prices)
        self.disabled = True
        view = discord.ui.View()
        view.add_item(self)
        await interaction.edit_original_response(embed=embed, view=view)


class GGDeals(commands.Cog):
    """Cog de consulta de ofertas do GG.deals."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.session: Optional[aiohttp.ClientSession] = None
        self.api_key: Optional[str] = getattr(bot, "ggdeals_api_key", None) or os.environ.get("GGDEALS_API_KEY")
        locale_path_str = getattr(bot, "ggdeals_locale", DEFAULT_LOCALE_PATH)
        self.locale_path = Path(locale_path_str)
        self.locale: dict = FALLBACK_LOCALE.copy()

    async def cog_load(self) -> None:
        self.session = aiohttp.ClientSession(
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT,
        )
        try:
            if self.locale_path.exists():
                with open(self.locale_path, "r", encoding="utf-8") as f:
                    loaded = yaml.safe_load(f)
                if isinstance(loaded, dict):
                    self.locale = loaded
                    log.info("Locale carregado de %s", self.locale_path)
                else:
                    log.warning("Arquivo de locale inválido, usando fallback mínimo em inglês.")
            else:
                log.warning("Arquivo de locale não encontrado em %s, usando fallback mínimo em inglês.", self.locale_path)
        except Exception as e:
            log.exception("Erro ao carregar locale, usando fallback mínimo em inglês.")
        log.info("GGDeals carregado com chave API %s.", "presente" if self.api_key else "AUSENTE")

    async def cog_unload(self) -> None:
        if self.session and not self.session.closed:
            await self.session.close()
        log.info("Sessão aiohttp encerrada.")

    def _headers(self) -> dict:
        h = {}
        if self.api_key:
            h["X-API-Key"] = self.api_key
        return h

    @staticmethod
    def _parse_price(price_data: dict) -> Optional[str]:
        if not price_data or "price" not in price_data:
            return None
        amount = price_data["price"].get("amount")
        currency = price_data["price"].get("currency", "USD")
        if amount is None:
            return None
        return f"{amount:.2f} {currency}"

    def _build_price_embed(self, game: Optional[dict], prices: dict) -> discord.Embed:
        loc_prices = self.locale["prices"]
        loc_misc = self.locale["misc"]

        title = game.get("title", loc_misc["unknown_game"]) if game else loc_prices["title"]
        slug = game.get("slug", "") if game else ""
        url = f"https://gg.deals/game/{slug}/" if slug else None

        embed = discord.Embed(title=title, url=url, color=discord.Color.green())

        if game and game.get("releaseDate"):
            embed.add_field(name=loc_prices["release_date"], value=game["releaseDate"], inline=True)

        best_price_str = self._parse_price(prices.get("bestPrice"))
        if best_price_str:
            store = prices.get("bestPrice", {}).get("store", loc_misc["unknown_store"])
            embed.add_field(name=loc_prices["best_price"], value=f"{best_price_str} ({store})", inline=False)

        hist_low = prices.get("historicalLow")
        hist_low_str = self._parse_price(hist_low) if hist_low else None
        if hist_low_str:
            hist_store = hist_low.get("store", loc_misc["unknown_store"]) if hist_low else "?"
            embed.add_field(name=loc_prices["historical_low"], value=f"{hist_low_str} ({hist_store})", inline=False)

        store_prices = prices.get("prices", [])[:5]
        if store_prices:
            store_lines = []
            for sp in store_prices:
                price_str = self._parse_price(sp)
                if not price_str:
                    continue
                store_name = sp.get("store", "Loja")
                drm = sp.get("drm", "")
                extra = f" ({drm})" if drm else ""
                store_lines.append(loc_prices["store_format"].format(store=store_name, drm=extra, price=price_str))
            if store_lines:
                embed.add_field(name=loc_prices["stores"], value="\n".join(store_lines), inline=False)

        embed.set_footer(text=loc_prices["footer"])
        return embed

    async def _search_games(self, query: str, limit: int = 5, currency: str = "USD") -> list[dict]:
        if not self.session:
            raise RuntimeError("Sessão HTTP não inicializada.")
        params = {"search": query, "limit": str(limit), "currency": currency}
        url = f"{API_BASE}/games/search"
        try:
            async with self.session.get(url, params=params, headers=self._headers()) as resp:
                if resp.status != 200:
                    log.error("Search API retornou status %d", resp.status)
                    raise ValueError(self.locale["errors"]["status_error"].format(status=resp.status))
                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.exception("Erro de rede ao buscar jogos")
            raise ConnectionError(self.locale["errors"]["connection_error"].format(error=e))
        games = data.get("data", [])
        if not games:
            log.info("Nenhum jogo encontrado para '%s'", query)
        return games

    async def _get_game_prices(self, game_id: int, currency: str = "USD") -> dict:
        if not self.session:
            raise RuntimeError("Sessão HTTP não inicializada.")
        url = f"{API_BASE}/games/{game_id}/prices"
        params = {"currency": currency}
        try:
            async with self.session.get(url, params=params, headers=self._headers()) as resp:
                if resp.status == 404:
                    raise ValueError(self.locale["errors"]["game_not_found"].format(game_id=game_id))
                if resp.status != 200:
                    log.error("Prices API retornou status %d para ID %d", resp.status, game_id)
                    raise ValueError(self.locale["errors"]["status_error"].format(status=resp.status))
                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.exception("Erro de rede ao buscar preços do jogo %d", game_id)
            raise ConnectionError(self.locale["errors"]["connection_error"].format(error=e))
        return data.get("data", {})

    @commands.hybrid_command(name="ggsearch", aliases=["ggs"])
    @app_commands.describe(query="Nome do jogo para buscar", currency="Moeda para exibição dos preços")
    @app_commands.choices(currency=CURRENCY_CHOICES)
    async def ggdeals_search(self, ctx: commands.Context, query: str, currency: str = "USD") -> None:
        await ctx.defer()
        loc_search = self.locale["search"]
        loc_err = self.locale["errors"]

        try:
            games = await self._search_games(query, limit=5, currency=currency)
        except (ValueError, ConnectionError) as e:
            embed = discord.Embed(title=loc_err["search_error"], description=str(e), color=discord.Color.red())
            await ctx.send(embed=embed)
            return

        if not games:
            embed = discord.Embed(
                title=loc_search["no_results"],
                description=loc_search["no_results_description"].format(query=query),
                color=discord.Color.orange(),
            )
            await ctx.send(embed=embed)
            return

        embed = discord.Embed(
            title=loc_search["title"].format(query=query),
            description=loc_search["description"],
            color=discord.Color.blue(),
        )
        for i, game in enumerate(games):
            title = game.get("title", self.locale["misc"]["unknown_game"])
            game_id = game["id"]
            price_str = self._parse_price(game.get("bestDeal", {})) or loc_search.get("no_price", "N/A")
            embed.add_field(
                name=loc_search["field_name"].format(index=i+1, title=title),
                value=loc_search["field_value"].format(game_id=game_id, price=price_str),
                inline=False,
            )

        view = discord.ui.View(timeout=120)
        view.add_item(GameSelect(games, self, currency))
        await ctx.send(embed=embed, view=view)

    @commands.hybrid_command(name="ggprice", aliases=["ggp"])
    @app_commands.describe(game="Nome ou ID do jogo", currency="Moeda para exibição dos preços")
    @app_commands.choices(currency=CURRENCY_CHOICES)
    async def ggdeals_price(self, ctx: commands.Context, game: str, currency: str = "USD") -> None:
        await ctx.defer()
        loc_err = self.locale["errors"]

        game_id = None
        game_data = None

        if game.isdigit():
            game_id = int(game)
            try:
                prices = await self._get_game_prices(game_id, currency)
            except (ValueError, ConnectionError) as e:
                embed = discord.Embed(title=loc_err["title"], description=str(e), color=discord.Color.red())
                await ctx.send(embed=embed)
                return
        else:
            try:
                games = await self._search_games(game, limit=1, currency=currency)
            except (ValueError, ConnectionError) as e:
                embed = discord.Embed(title=loc_err["search_error"], description=str(e), color=discord.Color.red())
                await ctx.send(embed=embed)
                return
            if not games:
                embed = discord.Embed(
                    title=self.locale["search"]["no_results"],
                    description=self.locale["search"]["no_results_description"].format(query=game),
                    color=discord.Color.orange(),
                )
                await ctx.send(embed=embed)
                return
            game_data = games[0]
            game_id = game_data["id"]
            try:
                prices = await self._get_game_prices(game_id, currency)
            except (ValueError, ConnectionError) as e:
                embed = discord.Embed(title=loc_err["title"], description=str(e), color=discord.Color.red())
                await ctx.send(embed=embed)
                return

        embed = self._build_price_embed(game_data, prices)
        await ctx.send(embed=embed)

async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(GGDeals(bot))
    log.info("GGDeals carregado.")
