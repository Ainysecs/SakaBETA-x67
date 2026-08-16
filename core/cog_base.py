import logging
from typing import Any
from discord.ext import commands
logger = logging.getLogger('saka.cogs')


class SakaCog(commands.Cog):
    """
    Base para todos os cogs da Saka.
    Fornece acesso rápido à config do cog e ao sistema de localização.
    """

    def __init__(self, bot: commands.Bot, cog_name: str, required_keys: list[str] | None = None):
        self.bot = bot
        self.cog_name = cog_name
        self.texts = self.bot.config.get_locale(cog_name, default={})

        if required_keys:
            missing = [k for k in required_keys if k not in self.texts]
            if missing:
                raise RuntimeError(
                    f"❌ Arquivo de localização '{cog_name}' está incompleto. "
                    f"Chaves faltando: {', '.join(missing)}"
                )

        logger.info(f"✅ Textos do módulo '{cog_name}' carregados com sucesso.")

    @property
    def config(self) -> dict[str, Any]:
        """Retorna o bloco de configuração deste cog (ex: sync.json)."""
        return self.bot.config.get(self.cog_name, {})

    def get_config(self, key: str, default: Any = None) -> Any:
        """Busca uma chave específica dentro do bloco do cog."""
        return self.bot.config.get(f"{self.cog_name}.{key}", default)

    def _text(self, key: str, **kwargs) -> str:
        """Busca uma mensagem no dicionário carregado e formata com placeholders."""
        msg = self.texts.get(key)
        if msg is None:
            logger.error(f"⚠️ Chave de texto '{key}' não encontrada no locale '{self.cog_name}'.")
            return f"⚠️ [FALTA TEXTO: {key}]"

        try:
            return msg.format(**kwargs)
        except KeyError as e:
            logger.error(
                f"⚠️ Placeholder '{{{e}}}' faltando no texto '{key}'. "
                f"Texto original: {msg}"
            )
            return f"⚠️ [Erro interno de formatação: {key}]"
