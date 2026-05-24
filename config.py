import os
import logging
from pathlib import Path

logger = logging.getLogger('saka.config')

class Config:
    """Gerenciador centralizado de configurações e estados do SakaBot."""
    
    # Caminhos base do projeto
    BASE_DIR = Path(__file__).resolve().parent
    CONFIG_DIR = BASE_DIR / "config"

    def __init__(self):
        # 1. Carrega Variáveis de Ambiente Críticas
        self.discord_token = os.getenv("DISCORD_TOKEN")
        self.ai_api_key = os.getenv("AI_API_KEY")
        self.is_production = bool(os.getenv("RENDER"))

        # 2. Carrega Dados de Arquivos Estáticos/Dinâmicos
        self.version = self._read_file("version.txt", default="v1.0.0")
        self.personality = self._read_file("Saka Personality.txt", default="Você é um assistente útil.")

    def _read_file(self, filename: str, default: str) -> str:
        """Método interno seguro para leitura de arquivos na pasta config."""
        file_path = self.CONFIG_DIR / filename
        try:
            if file_path.exists():
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read().strip()
                logger.debug(f"Configuração carregada: {filename}")
            else:
                logger.warning(f"⚠️ Arquivo {filename} não encontrado em {self.CONFIG_DIR}. Usando valor padrão.")
                return default
        except Exception as e:
            logger.error(f"❌ Erro crítico ao ler o arquivo {filename}: {e}")
            return default

# Instância única (Singleton) que será importada pelos outros módulos
settings = Config()
