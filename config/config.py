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
    BaseModel = Any # Fallback para a IDE não surtar

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    FileSystemEventHandler = object # Fallback

logger = logging.getLogger('saka.config')

# TypeVars para a IDE inferir tipos perfeitamente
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
        
        # Concorrência e Performance
        self._locks: dict[str, asyncio.Lock] = {}
        self._content_hashes: dict[str, str] = {} # DIRTY TRACKING: Hashes de arquivos
        self._observer: Observer | None = None    # WATCHDOG: Monitor de pasta

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado ou inválido: {self._config_dir}")
            return

        self._load_all_configs()

    # =================================================================
    #                     ACESSO, LEITURA E VALIDAÇÃO
    # =================================================================
    def get(self, dot_path: str, default: T = None) -> T | Any:
        keys = dot_path.split('.')
        current = self._data

        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default

        return copy.deepcopy(current) if isinstance(current, (dict, list, set)) else current

    def get_as(self, dot_path: str, model_class: type[M]) -> M | None:
        """[NOVO] Retorna a configuração validada estritamente por um modelo Pydantic."""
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
        if item in self._data:
            value = self._data[item]
            return copy.deepcopy(value) if isinstance(value, (dict, list, set)) else value
        raise AttributeError(f"Configuração raiz '{item}' não existe ou falhou ao carregar.")

    def __getitem__(self, key: str) -> Any:
        value = self.get(key)
        if value is None:
            raise KeyError(f"Chave de configuração '{key}' não encontrada.")
        return value

    # =================================================================
    #                  MODIFICAÇÃO E SALVAMENTO (ASSÍNCRONO)
    # =================================================================
    def set(self, dot_path: str, value: Any) -> None:
        keys = dot_path.split('.')
        current = self._data

        for key in keys[:-1]:
            if key in current and not isinstance(current[key], dict):
                logger.warning(f"⚠️ Atenção: Sobrescrevendo valor existente não-dicionário na chave '{key}'.")
                current[key] = {}
            elif key not in current:
                current[key] = {}
            current = current[key]

        current[keys[-1]] = value

    def __setitem__(self, key: str, value: Any) -> None:
        self.set(key, value)

    async def save(self, file_dot_path: str) -> bool:
        if file_dot_path not in self._file_map:
            logger.error(f"❌ Não é possível salvar '{file_dot_path}'. Caminho não mapeado.")
            return False

        if file_dot_path not in self._locks:
            self._locks[file_dot_path] = asyncio.Lock()

        async with self._locks[file_dot_path]:
            return await asyncio.to_thread(self._sync_save, file_dot_path)

    def _sync_save(self, file_dot_path: str) -> bool:
        file_path = self._file_map[file_dot_path]
        data_to_save = self.get(file_dot_path)
        
        # [NOVO] DIRTY TRACKING: Só salva se o conteúdo realmente mudou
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
                            f.write(str(data_to_save) + "\n")
                case '.toml':
                    if tomli_w is None:
                        logger.error("❌ 'tomli_w' ausente.")
                        return False
                    with open(file_path, "wb") as f:
                        tomli_w.dump(data_to_save, f)
                case _:
                    return False

            # Atualiza o hash na memória após salvar
            self._content_hashes[file_dot_path] = current_hash
            logger.debug(f"💾 Sucesso ao salvar: {file_path.relative_to(self._config_dir)}")
            return True

        except Exception as e:
            logger.error(f"❌ Erro ao salvar {file_path.name}: {e}", exc_info=True)
            return False

    async def save_all(self) -> None:
        logger.info("💾 Salvando todas as configurações no disco (se necessário)...")
        tasks = [self.save(key) for key in self._file_map]
        await asyncio.gather(*tasks)

    # =================================================================
    #                 HOT RELOAD (WATCHDOG) & RECARGA
    # =================================================================
    def start_watchdog(self) -> None:
        """[NOVO] Inicia o monitoramento de arquivos para Hot-Reload automático."""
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
            def __init__(self, bot_config: 'BotConfig', event_loop: asyncio.AbstractEventLoop):
                self.bot_config = bot_config
                self.loop = event_loop

            def on_modified(self, event: Any) -> None:
                if event.is_directory: return
                file_path = Path(event.src_path)
                
                # Joga a execução de volta para a thread principal do bot (segurança)
                self.loop.call_soon_threadsafe(self.bot_config._process_file, file_path)

        handler = _ConfigWatchdogHandler(self, loop)
        self._observer = Observer()
        self._observer.schedule(handler, str(self._config_dir), recursive=True)
        self._observer.start()
        logger.info("👀 Watchdog ativado! Vigiando configurações em tempo real.")

    async def reload(self) -> None:
        logger.info("🔄 Recarregando configurações manualmente na memória...")
        self._data.clear()
        self._file_map.clear()
        self._content_hashes.clear()
        await asyncio.to_thread(self._load_all_configs)

    # =================================================================
    #                         MOTOR INTERNO
    # =================================================================
    def _generate_hash(self, data: Any) -> str:
        """Gera um hash MD5 determinístico para o Dirty Tracking."""
        try:
            # Ordena as chaves para garantir que dicionários idênticos gerem hashes idênticos
            stable_str = json.dumps(data, sort_keys=True, ensure_ascii=True)
            return hashlib.md5(stable_str.encode()).hexdigest()
        except TypeError:
            # Fallback bruto caso o dado não seja serializável via JSON
            return str(hash(str(data)))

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
        # Check de segurança extra para evitar ler lixo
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
                    content_data = [line.strip() for line in raw_content.splitlines() if line.strip()]
                case '.json':
                    content_data = json.loads(raw_content)
                case '.yaml' | '.yml':
                    content_data = yaml.safe_load(raw_content)
                case '.toml':
                    content_data = tomllib.loads(raw_content)

            parts = self._get_path_parts(file_path)
            dot_key = ".".join(parts)
            
            # Novo conteúdo detectado pelo hash
            new_hash = self._generate_hash(content_data)
            if self._content_hashes.get(dot_key) == new_hash:
                return # Arquivo não mudou logicamente, ignora o processamento (perfeito pro Watchdog)

            current = self._data
            for part in parts[:-1]:
                if part not in current or not isinstance(current[part], dict):
                    current[part] = {}
                current = current[part]

            current[parts[-1]] = content_data
            self._file_map[dot_key] = file_path
            self._content_hashes[dot_key] = new_hash
            
            logger.debug(f"🔄 Configuração atualizada na RAM: '{dot_key}'")

        except UnicodeDecodeError:
            logger.error(f"❌ Erro de codificação (UTF-8) no arquivo: {file_path}")
        except (json.JSONDecodeError, yaml.YAMLError) as e:
            logger.error(f"❌ Erro de sintaxe no arquivo {file_path}: {e}")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao ler {file_path}: {e}", exc_info=True)
