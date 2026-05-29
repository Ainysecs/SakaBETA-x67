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
    tomllib = None

try:
    import tomli_w
except ImportError:
    tomli_w = None

logger = logging.getLogger('saka.config')

class BotConfig:
    """Carregador dinâmico, seguro e gerenciador de estado para configurações."""

    def __init__(self, config_path: str | Path | None = None) -> None:
        current_dir = Path(__file__).resolve().parent

        self._config_dir = Path(config_path).resolve() if config_path else current_dir

        self._exclude_files = {"config.py"}
        self._exclude_prefixes = (".", "secret", "credential") 
        self._exclude_dirs = {".git", ".venv", "__pycache__", "venv", "env"}

        self._data: dict[str, Any] = {}
        self._file_map: dict[str, Path] = {} 

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado ou inválido: {self._config_dir}")
            return

        self._load_all_configs()

    # =================================================================
    # ACESSO E LEITURA
    # =================================================================
    def __getattr__(self, item: str) -> Any:
        if item in self._data:
            value = self._data[item]
            return copy.deepcopy(value) if isinstance(value, (dict, list, set)) else value
        raise AttributeError(f"Configuração '{item}' não existe ou falhou ao carregar.")

    def get(self, key: str, default: Any = None) -> Any:
        try:
            return getattr(self, key)
        except AttributeError:
            return default

    def get_all(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    # =================================================================
    # MODIFICAÇÃO E SALVAMENTO
    # =================================================================
    def set(self, key: str, value: Any) -> None:
        """
        Atualiza o valor de uma configuração na memória. 
        Nota: Isso não salva no disco automaticamente. Use save(key) depois.
        """
        if key not in self._file_map:
            logger.warning(f"⚠️ Atualizando/Criando chave '{key}' que não possui arquivo físico mapeado.")
        self._data[key] = value

    def save(self, key: str) -> bool:
        """Salva a configuração específica de volta no seu arquivo original no disco."""
        if key not in self._file_map:
            logger.error(f"❌ Não é possível salvar '{key}'. O sistema não sabe de qual arquivo veio.")
            return False

        file_path = self._file_map[key]
        data_to_save = self._data.get(key)
        suffix = file_path.suffix.lower()

        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            if suffix == '.json':
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data_to_save, f, indent=4, ensure_ascii=False)
            elif suffix in ('.yaml', '.yml'):
                with open(file_path, "w", encoding="utf-8") as f:
                    yaml.dump(data_to_save, f, allow_unicode=True, default_flow_style=False)
            elif suffix == '.txt':
                with open(file_path, "w", encoding="utf-8") as f:
                    if isinstance(data_to_save, list):
                        f.write("\n".join(str(item) for item in data_to_save) + "\n")
                    else:
                        f.write(str(data_to_save) + "\n")
            elif suffix == '.toml':
                if tomli_w is None:
                    logger.error(f"❌ Biblioteca 'tomli_w' ausente. Instale com 'pip install tomli-w' para salvar '.toml'.")
                    return False
                with open(file_path, "wb") as f:
                    tomli_w.dump(data_to_save, f)
            
            logger.debug(f"💾 Sucesso ao salvar: {file_path.relative_to(self._config_dir)}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Erro ao salvar {file_path.name}: {e}")
            return False

    def save_all(self) -> None:
        """Salva todas as configurações que possuem arquivos mapeados."""
        logger.info("💾 Salvando todas as configurações no disco...")
        for key in self._file_map:
            self.save(key)

    # =================================================================
    # MOTOR INTERNO DE VARREDURA
    # =================================================================
    def reload(self) -> None:
        logger.info("🔄 Recarregando configurações do bot...")
        self._data.clear()
        self._file_map.clear()
        self._load_all_configs()

    def _sanitize_name(self, name: str) -> str:
        base_name = name.lower()
        base_name = re.sub(r'[\s\-]+', '_', base_name)
        base_name = re.sub(r'[^a-z0-9_]', '', base_name)
        if base_name and base_name[0].isdigit():
            base_name = f"config_{base_name}"
        return base_name

    def _generate_key(self, file_path: Path) -> str:
        rel_path = file_path.relative_to(self._config_dir)
        key_parts = [self._sanitize_name(part) for part in rel_path.parent.parts]
        key_parts.append(self._sanitize_name(file_path.stem))
        return "_".join(filter(None, key_parts))

    def _load_all_configs(self) -> None:
        supported_extensions = {'.txt', '.json', '.yaml', '.yml', '.toml'}

        for file_path in self._config_dir.rglob('*'):
            if not file_path.is_file():
                continue
            
            if any(part in self._exclude_dirs for part in file_path.parts):
                continue
            
            if file_path.name in self._exclude_files or file_path.name.lower().startswith(self._exclude_prefixes):
                continue
            if file_path.suffix.lower() not in supported_extensions:
                continue

            key = self._generate_key(file_path)
            if not key:
                continue
            if key in self._data:
                logger.warning(f"⚠️ Conflito de chaves: '{key}' já existe. '{file_path.name}' ignorado.")
                continue

            self._process_file(file_path, key)

    def _process_file(self, file_path: Path, key: str) -> None:
        try:
            raw_content = file_path.read_text(encoding="utf-8").strip()
            if not raw_content:
                logger.warning(f"⚠️ Arquivo vazio ignorado: {file_path.relative_to(self._config_dir)}")
                return

            suffix = file_path.suffix.lower()

            if suffix == '.txt':
                self._data[key] = [line.strip() for line in raw_content.splitlines() if line.strip()]
            elif suffix == '.json':
                self._data[key] = json.loads(raw_content)
            elif suffix in ('.yaml', '.yml'):
                self._data[key] = yaml.safe_load(raw_content)
            elif suffix == '.toml':
                if tomllib is None:
                    logger.error(f"❌ Biblioteca nativa 'tomllib' ausente. Python desatualizado? Impossível ler {file_path.name}.")
                    return
                self._data[key] = tomllib.loads(raw_content)

            self._file_map[key] = file_path

            logger.debug(f"✅ Carregado: {file_path.relative_to(self._config_dir)} -> bot_config.{key}")

        except UnicodeDecodeError:
            logger.error(f"❌ Erro de codificação (UTF-8 inválido) no arquivo: {file_path}")
        except (json.JSONDecodeError, yaml.YAMLError) as e:
            logger.error(f"❌ Erro de sintaxe no arquivo {file_path}: {e}")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao ler {file_path}: {e.__class__.__name__}: {e}")

bot_config = BotConfig()
