import asyncio
import copy
import hashlib
import json
import logging
import re
import tomllib
from pathlib import Path
from typing import Any, TypeVar

import yaml

# =================================================================
#                     DEPENDÊNCIAS OPCIONAIS
# =================================================================
try:
    import tomli_w
except ImportError:
    tomli_w = None

try:
    from pydantic import BaseModel, ValidationError
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    BaseModel = Any

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    FileSystemEventHandler = object

logger = logging.getLogger('saka.config')

T = TypeVar('T')
M = TypeVar('M', bound=BaseModel)

class BotConfig:
    def __init__(self, config_path: str | Path | None = None) -> None:
        current_dir = Path(__file__).resolve().parent

        self._config_dir = Path(config_path).resolve() if config_path else current_dir

        self._exclude_files = {"config.py"}
        self._exclude_prefixes = (".", "secret", "credential") 
        self._exclude_dirs = {".git", ".venv", "__pycache__", "venv", "env"}

        self._data: dict[str, Any] = {}
        self._file_map: dict[str, Path] = {} 

        self._locks: dict[str, asyncio.Lock] = {}
        self._content_hashes: dict[str, str] = {}
        self._observer: Observer | None = None

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado: {self._config_dir}")
            self._config_dir.mkdir(parents=True, exist_ok=True)

        self._load_all_configs()

    # =================================================================
    #                  ROTEAMENTO INTERNO E ACESSO
    # =================================================================
    def _resolve_path(self, dot_path: str) -> tuple[str, str]:
        """Descobre qual parte do dot_path é o arquivo e qual é a chave interna."""
        parts = dot_path.split('.')
        for i in range(len(parts), 0, -1):
            file_key = '.'.join(parts[:i])
            if file_key in self._data:
                return file_key, '.'.join(parts[i:])
        
        return parts[0], '.'.join(parts[1:])

    def get(self, dot_path: str, default: T = None) -> T | Any:
        file_key, inner_path = self._resolve_path(dot_path)
        
        if file_key not in self._data:
            return default

        current = self._data[file_key]
        
        if not inner_path:
            return copy.deepcopy(current) if isinstance(current, (dict, list, set)) else current

        for key in inner_path.split('.'):
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default

        return copy.deepcopy(current) if isinstance(current, (dict, list, set)) else current

    def get_as(self, dot_path: str, model_class: type[M]) -> M | None:
        if not PYDANTIC_AVAILABLE:
            logger.error("❌ Pydantic não está instalado. Use 'pip install pydantic'.")
            return None

        data = self.get(dot_path)
        if data is None:
            return None

        try:
            return model_class.model_validate(data)
        except ValidationError as e:
            logger.error(f"❌ Erro de validação Pydantic em '{dot_path}':\n{e}")
            return None

    def get_all(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    def __getattr__(self, item: str) -> Any:
        value = self.get(item)
        if value is None:
            raise AttributeError(f"Configuração raiz '{item}' não existe ou falhou ao carregar.")
        return value

    def __getitem__(self, key: str) -> Any:
        value = self.get(key)
        if value is None:
            raise KeyError(f"Chave de configuração '{key}' não encontrada.")
        return value

    # =================================================================
    #                 MODIFICAÇÃO E SALVAMENTO
    # =================================================================
    def set(self, dot_path: str, value: Any) -> None:
        file_key, inner_path = self._resolve_path(dot_path)

        if file_key not in self._data:
            self._data[file_key] = {} if inner_path else value

        if not inner_path:
            self._data[file_key] = value
            return

        keys = inner_path.split('.')
        current = self._data[file_key]

        for key in keys[:-1]:
            if key in current and not isinstance(current[key], dict):
                logger.warning(f"⚠️ Sobrescrevendo valor em '{key}' para transformá-lo em dicionário.")
                current[key] = {}
            elif key not in current:
                current[key] = {}
            current = current[key]

        current[keys[-1]] = value

    def __setitem__(self, key: str, value: Any) -> None:
        self.set(key, value)

    async def save(self, file_dot_path: str) -> bool:
        if file_dot_path not in self._file_map:
            parts = file_dot_path.split('.')
            new_path = self._config_dir.joinpath(*parts).with_suffix('.json')
            self._file_map[file_dot_path] = new_path
            logger.info(f"🆕 Criando novo arquivo de configuração mapeado para: {new_path.name}")

        if file_dot_path not in self._locks:
            self._locks[file_dot_path] = asyncio.Lock()

        async with self._locks[file_dot_path]:
            return await asyncio.to_thread(self._sync_save, file_dot_path)

    def _sync_save(self, file_dot_path: str) -> bool:
        file_path = self._file_map[file_dot_path]
        data_to_save = self.get(file_dot_path)

        current_hash = self._generate_hash(data_to_save)
        if self._content_hashes.get(file_dot_path) == current_hash:
            logger.debug(f"⚡ Dirty Tracking: '{file_dot_path}' não mudou. I/O ignorado.")
            return True

        suffix = file_path.suffix.lower()

        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            match suffix:
                case '.json':
                    with open(file_path, "w", encoding="utf-8") as f:
                        json.dump(data_to_save, f, indent=4, ensure_ascii=False)
                case '.yaml' | '.yml':
                    with open(file_path, "w", encoding="utf-8") as f:
                        yaml.dump(data_to_save, f, allow_unicode=True, default_flow_style=False)
                case '.txt':
                    with open(file_path, "w", encoding="utf-8") as f:
                        if isinstance(data_to_save, list):
                            f.write("\n".join(str(item) for item in data_to_save) + "\n")
                        else:
                            f.write(str(data_to_save))
                case '.toml':
                    if tomli_w is None:
                        logger.error("❌ 'tomli_w' ausente. Impossível salvar TOML.")
                        return False
                    with open(file_path, "wb") as f:
                        tomli_w.dump(data_to_save, f)
                case _:
                    return False

            self._content_hashes[file_dot_path] = current_hash
            logger.debug(f"💾 Sucesso ao salvar: {file_path.relative_to(self._config_dir)}")
            return True

        except Exception as e:
            logger.error(f"❌ Erro ao salvar {file_path.name}: {e}", exc_info=True)
            return False

    async def save_all(self) -> None:
        logger.info("💾 Salvando todas as configurações no disco (se necessário)...")
        tasks = [self.save(key) for key in self._file_map]
        if tasks:
            await asyncio.gather(*tasks)

    # =================================================================
    #                     HOT RELOAD e RECARGA
    # =================================================================
    def start_watchdog(self) -> None:
        if not WATCHDOG_AVAILABLE:
            logger.warning("⚠️ Watchdog ausente. Hot-Reload desativado. Instale 'watchdog'.")
            return

        if self._observer is not None:
            return

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            logger.error("❌ Watchdog precisa ser iniciado de dentro de uma corrotina rodando.")
            return

        class _ConfigWatchdogHandler(FileSystemEventHandler):
            def __init__(self, bot_config: 'BotConfig', event_loop: asyncio.AbstractEventLoop) -> None:
                self.bot_config = bot_config
                self.loop = event_loop

            def on_modified(self, event: Any) -> None:
                if event.is_directory:
                    return
                file_path = Path(event.src_path)
                self.loop.call_soon_threadsafe(self.bot_config._process_file, file_path)

        handler = _ConfigWatchdogHandler(self, loop)
        self._observer = Observer()
        self._observer.schedule(handler, str(self._config_dir), recursive=True)
        self._observer.start()
        logger.info("👀 Watchdog ativado! Vigiando configurações em tempo real.")

    def stop_watchdog(self) -> None:
        if self._observer is not None:
            self._observer.stop()
            self._observer.join()
            logger.info("🛑 Watchdog desativado com sucesso.")
            self._observer = None

    async def reload(self) -> None:
        logger.info("🔄 Recarregando configurações manualmente na memória...")
        self._data.clear()
        self._file_map.clear()
        self._content_hashes.clear()
        await asyncio.to_thread(self._load_all_configs)

    # =================================================================
    #                       MOTOR INTERNO
    # =================================================================
    def _generate_hash(self, data: Any) -> str:
        try:
            stable_str = json.dumps(data, sort_keys=True, ensure_ascii=True)
            return hashlib.md5(stable_str.encode()).hexdigest()
        except TypeError:
            return hashlib.md5(repr(data).encode()).hexdigest()

    def _sanitize_name(self, name: str) -> str:
        base_name = name.lower()
        base_name = re.sub(r'[\s\-]+', '_', base_name)
        base_name = re.sub(r'[^a-z0-9_]', '', base_name)
        if base_name and base_name[0].isdigit():
            base_name = f"config_{base_name}"
        return base_name

    def _get_path_parts(self, file_path: Path) -> list[str]:
        rel_path = file_path.relative_to(self._config_dir)
        parts = [self._sanitize_name(part) for part in rel_path.parent.parts]
        parts.append(self._sanitize_name(file_path.stem))
        return [p for p in parts if p]

    def _load_all_configs(self) -> None:
        supported_extensions = {'.txt', '.json', '.yaml', '.yml', '.toml'}

        for root, dirs, files in self._config_dir.walk():
            dirs[:] = [d for d in dirs if d not in self._exclude_dirs and not d.startswith('.')]

            for file_name in files:
                if file_name in self._exclude_files or file_name.lower().startswith(self._exclude_prefixes):
                    continue

                file_path = root / file_name
                if file_path.suffix.lower() not in supported_extensions:
                    continue

                self._process_file(file_path)

    def _process_file(self, file_path: Path) -> None:
        if file_path.name in self._exclude_files or file_path.suffix.lower() not in {'.txt', '.json', '.yaml', '.yml', '.toml'}:
            return

        try:
            raw_content = file_path.read_text(encoding="utf-8").strip()
            if not raw_content:
                return

            suffix = file_path.suffix.lower()
            content_data = None

            match suffix:
                case '.txt':
                    content_data = raw_content
                case '.json':
                    content_data = json.loads(raw_content)
                case '.yaml' | '.yml':
                    content_data = yaml.safe_load(raw_content)
                case '.toml':
                    content_data = tomllib.loads(raw_content)

            parts = self._get_path_parts(file_path)
            dot_key = ".".join(parts)

            new_hash = self._generate_hash(content_data)
            if self._content_hashes.get(dot_key) == new_hash:
                return

            self._data[dot_key] = content_data
            self._file_map[dot_key] = file_path
            self._content_hashes[dot_key] = new_hash

            logger.debug(f"🔄 Configuração atualizada na RAM: '{dot_key}'")

        except UnicodeDecodeError:
            logger.error(f"❌ Erro de codificação (UTF-8) no arquivo: {file_path}")
        except (json.JSONDecodeError, yaml.YAMLError, tomllib.TOMLDecodeError) as e:
            logger.error(f"❌ Erro de sintaxe no arquivo {file_path}: {e}")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao ler {file_path}: {e}", exc_info=True)

# =================================================================
#                     INSTÂNCIA GLOBAL
# =================================================================
bot_config = BotConfig()
