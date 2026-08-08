import asyncio
import logging
from typing import Optional, Any
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)

API_BASE = "https://www.gg.deals/api/v1"
USER_AGENT = "GGDealsDiscordBot/1.0"
TIMEOUT = aiohttp.ClientTimeout(total=15)

CURRENCIES = ["USD", "EUR", "GBP", "BRL", "CAD", "AUD", "JPY", "INR"]


class GameSelect(discord.ui.Select):
    """Dropdown para selecionar um jogo dos resultados da busca."""

    def __init__(self, games: list[dict], cog: "GGDeals", currency: str):
        self.games = games
        self.cog = cog
        self.currency = currency

        options = []
        for i, game in enumerate(games[:5]): 
            title = game.get("title", "Desconhecido")
            label = title[:100]
            price_info = game.get("bestDeal")
            price_str = ""
            if price_info and "price" in price_info:
                amount = price_info["price"].get("amount")
                curr = price_info["price"].get("currency", currency)
                if amount is not None:
                    price_str = f" - {amount:.2f} {curr}"
            description = f"ID: {game['id']}{price_str}"[:100]
            options.append(
                discord.SelectOption(
                    label=label,
                    value=str(game["id"]),
                    description=description,
                )
            )

        super().__init__(
            placeholder="Escolha um jogo para ver os detalhes...",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction) -> None:
        """Busca e exibe os preços do jogo selecionado."""
        await interaction.response.defer(ephemeral=False)
        game_id = int(self.values[0])

        try:
            prices = await self.cog._get_game_prices(game_id, self.currency)
        except Exception as e:
            log.exception("Erro ao obter preços do jogo %s", game_id)
            embed = discord.Embed(
                title="Erro",
                description=f"Não foi possível obter os preços.\n`{e}`",
                color=discord.Color.red(),
            )
            await interaction.edit_original_response(embed=embed, view=None)
            return

        game = next((g for g in self.games if g["id"] == game_id), None)
        embed = self.cog._build_price_embed(game, prices, self.currency)

        self.disabled = True
        view = discord.ui.View()
        view.add_item(self)
        await interaction.edit_original_response(embed=embed, view=view)


class GGDeals(commands.Cog):
    """Consulta ofertas de jogos no GG.deals."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.session: Optional[aiohttp.ClientSession] = None

    async def cog_load(self) -> None:
        """Cria a sessão HTTP quando o cog é carregado."""
        self.session = aiohttp.ClientSession(
            headers={"User-Agent": USER_AGENT},
            timeout=TIMEOUT,
        )
        log.info("Sessão aiohttp iniciada.")

    async def cog_unload(self) -> None:
        """Fecha a sessão HTTP quando o cog é descarregado."""
        if self.session and not self.session.closed:
            await self.session.close()
        log.info("Sessão aiohttp encerrada.")

    @staticmethod
    def _parse_price(price_data: dict) -> Optional[str]:
        """Extrai a string de preço formatada a partir de um bloco de preço."""
        if not price_data or "price" not in price_data:
            return None
        amount = price_data["price"].get("amount")
        currency = price_data["price"].get("currency", "USD")
        if amount is None:
            return None
        return f"{amount:.2f} {currency}"

    def _build_price_embed(
        self,
        game: Optional[dict],
        prices: dict,
        currency: str,
    ) -> discord.Embed:
        """Constrói o embed com informações de preços."""
        title = game.get("title", "Jogo Desconhecido") if game else "Preços"
        slug = game.get("slug", "") if game else ""
        url = f"https://gg.deals/game/{slug}/" if slug else None

        embed = discord.Embed(
            title=title,
            url=url,
            color=discord.Color.green(),
        )

        if game and game.get("releaseDate"):
            embed.add_field(name="Lançamento", value=game["releaseDate"], inline=True)

        best_price_str = self._parse_price(prices.get("bestPrice"))
        if best_price_str:
            store = prices.get("bestPrice", {}).get("store", "Desconhecida")
            embed.add_field(
                name="Melhor Preço Atual",
                value=f"{best_price_str} ({store})",
                inline=False,
            )

        hist_low = prices.get("historicalLow")
        hist_low_str = self._parse_price(hist_low) if hist_low else None
        if hist_low_str:
            hist_store = hist_low.get("store", "Desconhecida") if hist_low else "?"
            embed.add_field(
                name="Mínimo Histórico",
                value=f"{hist_low_str} ({hist_store})",
                inline=False,
            )

        # Lista de lojas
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
                store_lines.append(f"**{store_name}**{extra}: {price_str}")
            if store_lines:
                embed.add_field(
                    name="Lojas",
                    value="\n".join(store_lines),
                    inline=False,
                )

        embed.set_footer(text="Dados via GG.deals")
        return embed

    async def _search_games(self, query: str, limit: int = 5, currency: str = "USD") -> list[dict]:
        """Busca jogos pelo nome e retorna lista de dicionários."""
        if not self.session:
            raise RuntimeError("Sessão HTTP não inicializada.")

        params = {
            "search": query,
            "limit": str(limit),
            "currency": currency,
        }
        url = f"{API_BASE}/games/search"

        try:
            async with self.session.get(url, params=params) as resp:
                if resp.status != 200:
                    log.error("Search API retornou status %d", resp.status)
                    raise ValueError(f"API respondeu com status {resp.status}")

                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.exception("Erro de rede ao buscar jogos")
            raise ConnectionError(f"Erro de conexão com a API: {e}")

        games = data.get("data", [])
        if not games:
            log.info("Nenhum jogo encontrado para '%s'", query)
        return games

    async def _get_game_prices(self, game_id: int, currency: str = "USD") -> dict:
        """Obtém preços de um jogo pelo ID."""
        if not self.session:
            raise RuntimeError("Sessão HTTP não inicializada.")

        url = f"{API_BASE}/games/{game_id}/prices"
        params = {"currency": currency}

        try:
            async with self.session.get(url, params=params) as resp:
                if resp.status == 404:
                    raise ValueError(f"Jogo com ID {game_id} não encontrado.")
                if resp.status != 200:
                    log.error("Prices API retornou status %d para ID %d", resp.status, game_id)
                    raise ValueError(f"API respondeu com status {resp.status}")

                data = await resp.json()
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            log.exception("Erro de rede ao buscar preços do jogo %d", game_id)
            raise ConnectionError(f"Erro de conexão com a API: {e}")

        return data.get("data", {})

    @commands.hybrid_command(name="ggsearch", aliases=["ggs"])
    @app_commands.describe(
        query="Nome do jogo para buscar",
        currency="Moeda para exibição dos preços",
    )
    async def ggdeals_search(
        self,
        ctx: commands.Context,
        query: str,
        currency: str = commands.parameter(
            default="USD",
            choices=CURRENCIES,
            description="Moeda (USD, EUR, ...)",
        ),
    ) -> None:
        """Busca jogos e oferece um menu para ver detalhes de preços."""
        await ctx.defer()

        try:
            games = await self._search_games(query, limit=5, currency=currency)
        except (ValueError, ConnectionError) as e:
            embed = discord.Embed(
                title="Erro na busca",
                description=str(e),
                color=discord.Color.red(),
            )
            await ctx.send(embed=embed)
            return

        if not games:
            embed = discord.Embed(
                title="Nenhum jogo encontrado",
                description=f"Não encontrei resultados para `{query}`.",
                color=discord.Color.orange(),
            )
            await ctx.send(embed=embed)
            return

        embed = discord.Embed(
            title=f"Resultados para \"{query}\"",
            description="Selecione um jogo abaixo para ver os preços.",
            color=discord.Color.blue(),
        )
        for i, game in enumerate(games):
            title = game.get("title", "Sem título")
            game_id = game["id"]
            price_info = self._parse_price(game.get("bestDeal", {}))
            price_str = price_info if price_info else "N/D"
            embed.add_field(
                name=f"{i+1}. {title}",
                value=f"ID: `{game_id}` — Melhor oferta: {price_str}",
                inline=False,
            )

        view = discord.ui.View(timeout=120)
        view.add_item(GameSelect(games, self, currency))
        await ctx.send(embed=embed, view=view)

    @commands.hybrid_command(name="ggprice", aliases=["ggp"])
    @app_commands.describe(
        game="Nome ou ID do jogo",
        currency="Moeda para exibição dos preços",
    )
    async def ggdeals_price(
        self,
        ctx: commands.Context,
        game: str,
        currency: str = commands.parameter(
            default="USD",
            choices=CURRENCIES,
            description="Moeda (USD, EUR, ...)",
        ),
    ) -> None:
        """Mostra o preço atual e histórico de um jogo (pelo nome ou ID)."""
        await ctx.defer()

        game_id = None
        game_data = None

        if game.isdigit():
            game_id = int(game)
            try:
                prices = await self._get_game_prices(game_id, currency)
            except (ValueError, ConnectionError) as e:
                embed = discord.Embed(
                    title="Erro",
                    description=str(e),
                    color=discord.Color.red(),
                )
                await ctx.send(embed=embed)
                return
        else:
            try:
                games = await self._search_games(game, limit=1, currency=currency)
            except (ValueError, ConnectionError) as e:
                embed = discord.Embed(
                    title="Erro na busca",
                    description=str(e),
                    color=discord.Color.red(),
                )
                await ctx.send(embed=embed)
                return

            if not games:
                embed = discord.Embed(
                    title="Nenhum jogo encontrado",
                    description=f"Nenhum resultado para `{game}`.",
                    color=discord.Color.orange(),
                )
                await ctx.send(embed=embed)
                return

            game_data = games[0]
            game_id = game_data["id"]
            try:
                prices = await self._get_game_prices(game_id, currency)
            except (ValueError, ConnectionError) as e:
                embed = discord.Embed(
                    title="Erro ao obter preços",
                    description=str(e),
                    color=discord.Color.red(),
                )
                await ctx.send(embed=embed)
                return

        embed = self._build_price_embed(game_data, prices, currency)
        await ctx.send(embed=embed)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(GGDeals(bot))
    log.info("GGDeals carregado.")
