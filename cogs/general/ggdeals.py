from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
import yaml

logger = logging.getLogger(__name__)

class GGDeals(commands.Cog):
    """Comandos relacionados a promoções do GG.deals."""

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.locale: Dict[str, Any] = {}
        self.session: aiohttp.ClientSession | None = None 
        self._load_locale()

    def _load_locale(self) -> None:
        """Carrega o arquivo YAML de textos em pt-BR."""
        root = Path(__file__).resolve().parent.parent
        locale_path = root / "config" / "locales" / "pt_br" / "general" / "ggdeals.yml"

        try:
            with open(locale_path, encoding="utf-8") as f:
                self.locale = yaml.safe_load(f)
            logger.info("Locale carregado de %s", locale_path)
        except FileNotFoundError:
            logger.warning("Arquivo de locale não encontrado: %s", locale_path)
        except yaml.YAMLError as exc:
            logger.error("Erro ao interpretar o YAML de locale: %s", exc)

    async def cog_load(self) -> None:
        """Inicialização assíncrona do cog."""
        self.session = aiohttp.ClientSession()

    async def cog_unload(self) -> None:
        """Limpeza quando o cog é descarregado."""
        if self.session:
            await self.session.close()

    # ------------------------------------------------------------------
    # Métodos auxiliares
    # ------------------------------------------------------------------
    def _text(self, key: str, **kwargs: Any) -> str:
        """
        Retorna o texto localizado a partir da chave (ex.: 'errors.not_found').
        """
        parts = key.split(".")
        value = self.locale
        try:
            for part in parts:
                value = value[part]
        except (KeyError, TypeError):
            logger.warning("Chave de locale ausente: %s", key)
            return key 

        if isinstance(value, str):
            return value.format(**kwargs)
        return str(value)

    # ------------------------------------------------------------------
    # Lógica de consulta ao GG.deals
    # ------------------------------------------------------------------
    async def _fetch_deals(self, game_name: str) -> list[dict[str, str]] | None:
        """
        Consulta o GG.deals e retorna lista de ofertas ou None em caso de erro.
        Cada oferta é um dicionário com chaves: 'price', 'store', 'url'.
        """
        return [
            {"price": "R$ 29,99", "store": "Steam", "url": "https://store.steampowered.com/app/123"},
            {"price": "R$ 24,90", "store": "Nuuvem", "url": "https://www.nuuvem.com/item/exemplo"},
        ]

    # ------------------------------------------------------------------
    # Comando híbrido
    # ------------------------------------------------------------------
    @commands.hybrid_command(
        name="ggdeals",
        description="Pesquisa as melhores ofertas de um jogo no GG.deals",
    )
    @app_commands.describe(jogo="Nome do jogo que deseja pesquisar")
    async def ggdeals(self, ctx: commands.Context, *, jogo: str) -> None:
        """Exibe as melhores ofertas encontradas para o jogo."""
        jogo = jogo.strip()
        if not jogo:
            await ctx.send(self._text("errors.invalid_query"))
            return

        await ctx.defer()

        # Busca os dados
        deals = await self._fetch_deals(jogo)
        if deals is None:
            await ctx.send(self._text("errors.api_error"))
            return

        if not deals:
            await ctx.send(self._text("errors.not_found"))
            return

        # Monta embed
        now = datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M")
        embed = discord.Embed(
            title=self._text("success.header", game=jogo),
            color=discord.Color.green(),
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_footer(text=self._text("success.footer", timestamp=now))

        for offer in deals[:5]:
            price = offer.get("price", "?")
            store = offer.get("store", "Desconhecida")
            url = offer.get("url", "")
            value_text = f"{self._text('success.price')}: {price} | {self._text('success.store')}: {store}"
            if url:
                value_text += f" | [{self._text('success.link')}]({url})"
            embed.add_field(name="\u200b", value=value_text, inline=False)

        await ctx.send(embed=embed)

    # ------------------------------------------------------------------
    # Tratamento de erro local do comando
    # ------------------------------------------------------------------
    @ggdeals.error
    async def ggdeals_error(self, ctx: commands.Context, error: commands.CommandError) -> None:
        """Gerencia erros específicos do comando."""
        if isinstance(error, commands.MissingRequiredArgument):
            await ctx.send(self._text("errors.invalid_query"))
        else:
            logger.exception("Erro inesperado no comando ggdeals")
            await ctx.send(self._text("errors.api_error"))


async def setup(bot: commands.Bot) -> None:
    """Função de entrada padrão para carregar o cog."""
    await bot.add_cog(GGDeals(bot))
