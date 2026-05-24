import os
import logging
from pathlib import Path

logger = logging.getLogger('saka.config')

class Config:
    """Gerenciador centralizado de configurações e estados do SakaBot."""
    
    # Type hints na classe ajudam o autocompletar em outros módulos
    BASE_DIR: Path = Path(__file__).resolve().parent
    CONFIG_DIR: Path = BASE_DIR / "config"

    def __init__(self):
        # 1. Carrega Variáveis de Ambiente Críticas
        self.discord_token: str | None = os.getenv("DISCORD_TOKEN")
        self.ai_api_key: str | None = os.getenv("AI_API_KEY")
        
        # Parse seguro de booleano (aceita "1", "true", "True", "yes")
        # Se os.getenv retornar None, o .lower() daria erro, por isso usamos "" como fallback
        self.is_production: bool = os.getenv("RENDER", "").lower() in ("true", "1", "yes")

        # Valida se o bot tem o mínimo para funcionar
        self._validate_critical_envs()

        # 2. Carrega Dados de Arquivos Estáticos/Dinâmicos
        self.version: str = self._read_file("version.txt", default="v1.0.0")
        self.personality: str = self._read_file("Saka Personality.txt", default="Você é um assistente útil.")

    def _validate_critical_envs(self) -> None:
        """Garante que as variáveis vitais existam. Falha rápido se faltar algo."""
        if not self.discord_token:
            logger.critical("🚨 DISCORD_TOKEN ausente! Verifique as variáveis de ambiente.")
            # Descomente a linha abaixo se quiser impedir o bot de iniciar sem token
            # raise ValueError("DISCORD_TOKEN não foi configurado.")
            
        if not self.ai_api_key:
            logger.warning("⚠️ AI_API_KEY ausente. Funcionalidades de IA podem falhar.")

    def _read_file(self, filename: str, default: str) -> str:
        """Método interno seguro para leitura de arquivos na pasta config."""
        file_path = self.CONFIG_DIR / filename
        
        # Inverte a lógica (Early Return): Trata primeiro se não existe e sai da função.
        if not file_path.exists():
            logger.warning(f"⚠️ Arquivo {filename} não encontrado em {self.CONFIG_DIR}. Usando valor padrão.")
            return default

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                
            # Log ANTES do return
            logger.debug(f"✅ Configuração carregada: {filename}")
            return content
            
        except Exception as e:
            # exc_info=True anexa a linha exata que deu erro no log, ajuda muito no debug
            logger.error(f"❌ Erro crítico ao ler o arquivo {filename}: {e}", exc_info=True)
            return default

# Instância única (Singleton) que será importada pelos outros módulos
settings = Config()
