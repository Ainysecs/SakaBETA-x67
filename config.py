import logging
from pathlib import Path

logger = logging.getLogger('saka.config')

class BotConfig:
    """Gerencia estritamente os dados de comportamento guardados na pasta /config."""
    
    BASE_DIR: Path = Path(__file__).resolve().parent
    CONFIG_DIR: Path = BASE_DIR / "config"

    def __init__(self) -> None:
        # Carrega apenas os dados dos arquivos de configuração/comportamento
        self.version: str = self._read_file("version.txt", default="v1.0.0")
        self.personality: str = self._read_file("saka_personality.txt", default="Você é um assistente útil.")

    def _read_file(self, filename: str, default: str) -> str:
        """Método seguro para leitura de arquivos na pasta config."""
        file_path = self.CONFIG_DIR / filename
        
        if not file_path.exists():
            logger.warning(f"⚠️ Arquivo {filename} não encontrado em {self.CONFIG_DIR}. Usando valor padrão.")
            return default

        try:
            content = file_path.read_text(encoding="utf-8").strip()
            logger.debug(f"✅ Configuração carregada: {filename}")
            return content
        except Exception as e:
            logger.error(f"❌ Erro ao ler o arquivo {filename}: {e}", exc_info=True)
            return default

# Instância única para carregar as configurações de comportamento
bot_config = BotConfig()
