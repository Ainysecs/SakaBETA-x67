import json
import logging
import tomllib
from pathlib import Path
import yaml

logger = logging.getLogger('saka.config')

class BotConfig:
    """Carregador dinâmico e universal de configurações (.txt, .json, .yaml, .toml)."""
    
    CONFIG_DIR: Path = Path(__file__).resolve().parent
    
    # Arquivos ignorados na varredura
    EXCLUDE_FILES = {"config.py", "variables.txt"}

    def __init__(self) -> None:
        self._load_all_configs()

    def _format_key(self, filename: str) -> str:
        """Converte o nome do arquivo para um atributo válido em Python (snake_case)."""
        base_name = Path(filename).stem 
        return base_name.replace(" ", "_").replace("-", "_").lower()

    def _load_all_configs(self) -> None:
        """Varre recursivamente a pasta processando cada extensão com seu respectivo leitor."""
        
        for file_path in self.CONFIG_DIR.rglob('*'):
            if not file_path.is_file() or file_path.name in self.EXCLUDE_FILES:
                continue

            key = self._format_key(file_path.name)
            suffix = file_path.suffix.lower()

            try:
                # 1. Suporte a TEXTO PLANO
                if suffix == '.txt':
                    content = file_path.read_text(encoding="utf-8").strip()
                    setattr(self, key, content)
                    logger.debug(f"✅ TXT carregado: {file_path.name} -> bot_config.{key}")
                    
                # 2. Suporte a JSON
                elif suffix == '.json':
                    content = json.loads(file_path.read_text(encoding="utf-8"))
                    setattr(self, key, content)
                    logger.debug(f"✅ JSON carregado: {file_path.name} -> bot_config.{key}")
                    
                # 3. Suporte a YAML / YML
                elif suffix in ('.yaml', '.yml'):
                    # yaml.safe_load impede a execução de códigos maliciosos injetados no arquivo
                    content = yaml.safe_load(file_path.read_text(encoding="utf-8"))
                    setattr(self, key, content)
                    logger.debug(f"✅ YAML carregado: {file_path.name} -> bot_config.{key}")
                    
                # 4. Suporte a TOML
                elif suffix == '.toml':
                    # tomllib.loads lê strings no formato TOML
                    content = tomllib.loads(file_path.read_text(encoding="utf-8"))
                    setattr(self, key, content)
                    logger.debug(f"✅ TOML carregado: {file_path.name} -> bot_config.{key}")
                    
            except Exception as e:
                logger.error(f"❌ Erro crítico ao ler {file_path.name}: {e}", exc_info=True)

bot_config = BotConfig()
