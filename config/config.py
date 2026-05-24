import json
import logging
import re
import copy
from pathlib import Path
from typing import Any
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
        # Descobre a pasta onde este arquivo (config.py) está no momento
        base_dir = Path(__file__).resolve().parent
        
        # Se ele já estiver na pasta 'config', usa ela. 
        # Se alguem acidentalmente mover o arquivo para a raiz, ele força a busca por uma pasta chamada 'config'.
        default_dir = base_dir if base_dir.name == "config" else base_dir / "config"
        
        self._config_dir = Path(config_path).resolve() if config_path else default_dir
        self._exclude_files = {"config.py", "variables.txt"}
        self._exclude_dirs = {".git", ".venv", "__pycache__"} # Evita ler lixo

        # Isola as configurações em um dicionário privado
        self._data: dict[str, Any] = {}

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado ou inválido: {self._config_dir}")
            return

        self._load_all_configs()

    def __getattr__(self, item: str) -> Any:
        """Permite acessar as configs como atributos (ex: bot_config.database)."""
        if item in self._data:
            return self._data[item]
        raise AttributeError(f"Configuração '{item}' não existe ou falhou ao carregar.")

    def reload(self) -> None:
        """Limpa as configurações atuais e relê todos os arquivos do zero."""
        logger.info("🔄 Recarregando configurações do bot...")
        self._data.clear()
        self._load_all_configs()

    def _sanitize_name(self, name: str) -> str:
        """Converte uma string (nome de arquivo ou pasta) para um formato Python seguro."""
        base_name = name.lower()

        # Substitui espaços e hífens por underline
        base_name = re.sub(r'[\s\-]+', '_', base_name)
        # Remove qualquer caractere que não seja letra, número ou underline
        base_name = re.sub(r'[^a-z0-9_]', '', base_name)

        # Variáveis em Python não podem começar com números
        if base_name and base_name[0].isdigit():
            base_name = f"config_{base_name}"

        return base_name

    def _generate_key(self, file_path: Path) -> str:
        """
        Gera a chave do dicionário com base na estrutura de pastas.
        Ex: 'geral/database/prod.json' vira 'geral_database_prod'
        """
        # Pega o caminho do arquivo relativo à pasta raiz de configurações
        rel_path = file_path.relative_to(self._config_dir)

        key_parts = []
        # Adiciona o nome de cada subpasta higienizado
        for part in rel_path.parent.parts:
            key_parts.append(self._sanitize_name(part))

        # Adiciona o nome do arquivo higienizado (sem a extensão)
        key_parts.append(self._sanitize_name(file_path.stem))

        # Junta tudo com underline, ignorando partes vazias
        return "_".join(filter(None, key_parts))

    def _load_all_configs(self) -> None:
        """Varre a pasta processando cada extensão com segurança e suportando subpastas."""
        supported_extensions = {'.txt', '.json', '.yaml', '.yml', '.toml'}

        for file_path in self._config_dir.rglob('*'):
            # Ignora se o arquivo estiver dentro de pastas ocultas ou ambientes virtuais
            if any(part in self._exclude_dirs for part in file_path.parts):
                continue

            if not file_path.is_file():
                continue

            if file_path.name in self._exclude_files:
                continue

            suffix = file_path.suffix.lower()
            if suffix not in supported_extensions:
                continue

            # Gera a chave combinando as subpastas e o nome do arquivo
            key = self._generate_key(file_path)

            if not key:
                logger.warning(f"⚠️ Ignorando '{file_path.name}': Nome não resultou em chave válida.")
                continue

            if key in self._data:
                logger.warning(f"⚠️ Conflito de chaves: A chave '{key}' já existe. O arquivo '{file_path}' será ignorado.")
                continue

            try:
                raw_content = file_path.read_text(encoding="utf-8").strip()
                if not raw_content:
                    logger.warning(f"⚠️ Arquivo vazio ignorado: {file_path.relative_to(self._config_dir)}")
                    continue

                content: Any = None

                if suffix == '.txt':
                    content = raw_content

                elif suffix == '.json':
                    content = json.loads(raw_content)

                elif suffix in ('.yaml', '.yml'):
                    content = yaml.safe_load(raw_content)

                elif suffix == '.toml':
                    if tomllib is None:
                        logger.error(f"❌ Não foi possível ler {file_path.name}: Biblioteca 'tomli' não instalada.")
                        continue
                    content = tomllib.loads(raw_content)

                self._data[key] = content
                logger.debug(f"✅ Carregado: {file_path.relative_to(self._config_dir)} -> bot_config.{key}")

            except UnicodeDecodeError:
                logger.error(f"❌ Erro de codificação (UTF-8 inválido) no arquivo: {file_path}")
            except json.JSONDecodeError as e:
                logger.error(f"❌ Erro de sintaxe JSON no arquivo {file_path}: {e}")
            except yaml.YAMLError as e:
                logger.error(f"❌ Erro de sintaxe YAML no arquivo {file_path}: {e}")
            except Exception as e:
                logger.error(f"❌ Erro crítico ao ler {file_path}: {e.__class__.__name__}: {e}")

    def get_all(self) -> dict[str, Any]:
        """Retorna uma cópia profunda (segura) de todas as configs carregadas."""
        return copy.deepcopy(self._data)

bot_config = BotConfig()