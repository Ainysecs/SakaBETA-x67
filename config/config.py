import json
import logging
import tomllib
from pathlib import Path
import yaml

logger = logging.getLogger('saka.config')

class BotConfig:
    """Carregador dinâmico e universal de configurações (.txt, .json, .yaml, .toml)."""
    
    def __init__(self, config_path: str | Path | None = None) -> None:
        # Permite injetar um diretório diferente
        self._config_dir = Path(config_path).resolve() if config_path else Path(__file__).resolve().parent
        
        # Arquivos ignorados na varredura
        self._exclude_files = {"config.py", "variables.txt"}
        self._load_all_configs()

    def _format_key(self, filename: str) -> str:
        """Converte o nome do arquivo para um atributo válido em Python (snake_case)."""
        base_name = Path(filename).stem 
        return base_name.replace(" ", "_").replace("-", "_").lower()

    def _load_all_configs(self) -> None:
        """Varre recursivamente a pasta processando cada extensão com seu respectivo leitor."""
        
        for file_path in self._config_dir.rglob('*'):
            if not file_path.is_file() or file_path.name in self._exclude_files:
                continue

            key = self._format_key(file_path.name)
            suffix = file_path.suffix.lower()

            # Proteção contra sobrescrita de atributos internos ou colisões de nome
            if hasattr(self, key):
                logger.warning(f"⚠️ Conflito detectado: '{key}' já existe. O arquivo {file_path.name} será ignorado.")
                continue

            try:
                # 1. Suporte a TEXTO PLANO
                if suffix == '.txt':
                    content = file_path.read_text(encoding="utf-8").strip()
                    
                # 2. Suporte a JSON
                elif suffix == '.json':
                    content = json.loads(file_path.read_text(encoding="utf-8"))
                    
                # 3. Suporte a YAML / YML
                elif suffix in ('.yaml', '.yml'):
                    content = yaml.safe_load(file_path.read_text(encoding="utf-8"))
                    
                # 4. Suporte a TOML
                elif suffix == '.toml':
                    content = tomllib.loads(file_path.read_text(encoding="utf-8"))
                    
                else:
                    # Ignora arquivos com extensões desconhecidas sem gerar erro
                    continue

                # Define o atributo apenas após garantir que o conteúdo foi lido com sucesso
                setattr(self, key, content)
                logger.debug(f"✅ Arquivo carregado: {file_path.name} -> bot_config.{key}")

            except Exception as e:
                logger.error(f"❌ Erro crítico ao ler {file_path.name}: {e}", exc_info=True)

# Instanciação com o diretório padrão
bot_config = BotConfig()
