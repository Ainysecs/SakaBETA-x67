import json
import logging
import re
from pathlib import Path
import yaml

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib  # type: ignore
    except ImportError:
        tomllib = None

logger = logging.getLogger('saka.config')

class BotConfig:
    """Carregador dinâmico, seguro e isolado de configurações (.txt, .json, .yaml, .toml)."""
    
    def __init__(self, config_path: str | Path | None = None) -> None:
        self._config_dir = Path(config_path).resolve() if config_path else Path(__file__).resolve().parent
        self._exclude_files = {"config.py", "variables.txt"}
        
        # Isola as configurações em um dicionário privado para não poluir a classe
        self._data: dict[str, any] = {}
        
        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado ou inválido: {self._config_dir}")
            return
            
        self._load_all_configs()

    def __getattr__(self, item: str) -> any:
        """
        Permite acessar as configs como atributos (ex: bot_config.database).
        Isso substitui o perigoso `setattr` na instância da classe.
        """
        if item in self._data:
            return self._data[item]
        raise AttributeError(f"Configuração '{item}' não existe ou falhou ao carregar.")

    def _format_key(self, filename: str) -> str:
        """Converte o nome do arquivo para um formato Python seguro."""
        base_name = Path(filename).stem.lower()
        
        # Substitui espaços e hifens por underscore
        base_name = re.sub(r'[\s\-]+', '_', base_name)
        # Remove qualquer coisa que não seja letra, número ou underscore
        base_name = re.sub(r'[^a-z0-9_]', '', base_name)
        
        if base_name and base_name[0].isdigit():
            base_name = f"config_{base_name}"
            
        return base_name

    def _load_all_configs(self) -> None:
        """Varre recursivamente a pasta processando cada extensão com segurança."""
        
        # Filtra apenas os tipos suportados antes de tentar abrir
        supported_extensions = {'.txt', '.json', '.yaml', '.yml', '.toml'}
        
        for file_path in self._config_dir.rglob('*'):
            if not file_path.is_file():
                continue
                
            if file_path.name in self._exclude_files:
                continue

            suffix = file_path.suffix.lower()
            if suffix not in supported_extensions:
                continue

            key = self._format_key(file_path.name)

            # Evita chaves vazias caso o nome do arquivo fosse só caracteres especiais
            if not key:
                logger.warning(f"⚠️ Ignorando '{file_path.name}': Nome não resultou em chave válida.")
                continue

            if key in self._data:
                logger.warning(f"⚠️ Conflito de chaves: A chave '{key}' já existe. '{file_path.name}' será ignorado.")
                continue

            try:
                # Verificação de arquivo vazio
                raw_content = file_path.read_text(encoding="utf-8").strip()
                if not raw_content:
                    logger.warning(f"⚠️ Arquivo vazio ignorado: {file_path.name}")
                    continue

                # Processamento por tipo
                content = None
                
                if suffix == '.txt':
                    content = raw_content
                    
                elif suffix == '.json':
                    content = json.loads(raw_content)
                    
                elif suffix in ('.yaml', '.yml'):
                    content = yaml.safe_load(raw_content)
                    
                elif suffix == '.toml':
                    if tomllib is None:
                        logger.error(f"❌ Não foi possível ler {file_path.name}: Biblioteca 'tomli' não instalada (necessária no Python < 3.11).")
                        continue
                    content = tomllib.loads(raw_content)

                # Salva no dicionário isolado
                self._data[key] = content
                logger.debug(f"✅ Arquivo carregado: {file_path.name} -> bot_config.{key}")

            # Capturas de erros específicas
            except UnicodeDecodeError:
                logger.error(f"❌ Erro de codificação (UTF-8 inválido) no arquivo: {file_path.name}")
            except json.JSONDecodeError as e:
                logger.error(f"❌ Erro de sintaxe JSON no arquivo {file_path.name}: {e}")
            except yaml.YAMLError as e:
                logger.error(f"❌ Erro de sintaxe YAML no arquivo {file_path.name}: {e}")
            except Exception as e:
                # Para `tomllib.TOMLDecodeError` e erros de I/O imprevisíveis
                logger.error(f"❌ Erro crítico ao ler {file_path.name}: {e.__class__.__name__}: {e}")

    def get_all(self) -> dict:
        """Método extra para facilitar visualização de todas as configs carregadas."""
        return self._data.copy()
        
bot_config = BotConfig()
