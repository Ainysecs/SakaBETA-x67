""""
<<< gerenciador de configuracoes >>>

Suporta multiplos formatos (JSON, YAML, TOML, TXT), carregamento recursivo,
acesso via dot notation, validacoes com Pydantic,hot-reload com watchdog,
escrita atomica, bloqueio entre processos e notificacoes de mudancas.

Requer Python 3.11+. Dependencias opcionais:
    - pydantic
    - watchdog
    - tomli_w
    - filelock
"""

import asyncio
import copy
import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar, overload
import yaml

# -----------------------------------------------------------------------------
# Dependencias opcionais
# -----------------------------------------------------------------------------
try:
    import tomli_w
except ImportError:
    tomli_w = None

try:
    import tomllib
except ImportError:  # Python < 3.11
    tomllib = None

try:
    from pydantic import BaseModel, ValidationError
    PYDANTIC_AVAILABLE = True
except ImportError:
    PYDANTIC_AVAILABLE = False
    BaseModel = Any
    ValidationError = Exception

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer
    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    FileSystemEventHandler = object
    Observer = None

try:
    from filelock import FileLock, Timeout
    FILELOCK_AVAILABLE = True
except ImportError:
    FILELOCK_AVAILABLE = False
    FileLock = None
    Timeout = None

logger = logging.getLogger(__name__)

T = TypeVar("T")
M = TypeVar("M", bound=BaseModel)


class BotConfig:
    """
    Gerenciador central de configuracoes.

    O diretorio de configuracoes e varrido recursivamente em busca de arquivos
    com extensoes suportadas. Cada arquivo e mapeado para uma chave raiz
    (dot_path) baseada no caminho relativo sanitizado.

    Exemplos de uso:
        cfg = BotConfig("./config")
        valor = cfg.get("saka.idioma_base", "pt_br")
        cfg.set("saka.idioma_base", "en")
        await cfg.save("saka")

        # ValidaÃ§Ã£o com Pydantic
        model = cfg.get_as("saka", MeuModelo)

        # Hot reload
        cfg.start_watchdog()
    """

    # -------------------------------------------------------------------------
    # Inicializacao
    # -------------------------------------------------------------------------
    def __init__(self, config_path: str | Path | None = None) -> None:
        current_dir = Path(__file__).resolve().parent
        self._config_dir = Path(config_path).resolve() if config_path else current_dir

        self._exclude_files = {"config.py"}
        self._exclude_prefixes = (".", "secret", "credential")
        self._exclude_dirs = {".git", ".venv", "__pycache__", "venv", "env"}

        # Dados em memoria
        self._data: Dict[str, Any] = {}
        self._file_map: Dict[str, Path] = {}
        self._content_hashes: Dict[str, str] = {}

        # Controle de concorrencia
        self._locks: Dict[str, asyncio.Lock] = {}
        self._thread_lock = threading.RLock()  # protege _data e _file_map

        # Watchdog
        self._observer: Optional[Observer] = None
        self._watchdog_timers: Dict[str, threading.Timer] = {}

        # Listeners para notificacoes de mudancas
        self._listeners: List[Callable[[str, Any], None]] = []

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error("DiretÃ³rio de configuraÃ§Ã£o nÃ£o encontrado: %s", self._config_dir)
            self._config_dir.mkdir(parents=True, exist_ok=True)

        self._load_all_configs()

    # -------------------------------------------------------------------------
    # Resolucao de caminhos e acesso
    # -------------------------------------------------------------------------
    def _resolve_path(self, dot_path: str) -> tuple[str, str]:
        """Divide o dot_path em (chave_do_arquivo, caminho_interno)."""
        parts = dot_path.split(".")
        for i in range(len(parts), 0, -1):
            file_key = ".".join(parts[:i])
            if file_key in self._data:
                return file_key, ".".join(parts[i:])
        # Se nenhum prefixo for encontrado, assume o primeiro segmento como chave
        return parts[0], ".".join(parts[1:])

    @overload
    def get(self, dot_path: str) -> Any: ...

    @overload
    def get(self, dot_path: str, default: T) -> T: ...

    def get(self, dot_path: str, default: Any = None) -> Any:
        """
        Retorna o valor associado ao dot_path.

        Se o valor for dict, list ou set, retorna uma cÃ³pia profunda para
        evitar alteraÃ§Ãµes acidentais no estado interno.
        """
        file_key, inner_path = self._resolve_path(dot_path)
        with self._thread_lock:
            if file_key not in self._data:
                return default
            current = self._data[file_key]
            if not inner_path:
                return self._deepcopy_if_needed(current)
            for key in inner_path.split("."):
                if isinstance(current, dict) and key in current:
                    current = current[key]
                else:
                    return default
            return self._deepcopy_if_needed(current)

    @staticmethod
    def _deepcopy_if_needed(value: Any) -> Any:
        if isinstance(value, (dict, list, set)):
            return copy.deepcopy(value)
        return value

    def get_as(self, dot_path: str, model_class: type[M]) -> Optional[M]:
        """Valida e retorna um modelo Pydantic a partir da configuraÃ§Ã£o."""
        if not PYDANTIC_AVAILABLE:
            logger.error("Pydantic nÃ£o estÃ¡ instalado.")
            return None
        data = self.get(dot_path)
        if data is None:
            return None
        try:
            return model_class.model_validate(data)
        except ValidationError as e:
            logger.error("Erro de validaÃ§Ã£o Pydantic em '%s':\n%s", dot_path, e)
            return None

    def get_locale(self, module_path: str, default: Optional[Dict[str, str]] = None) -> Dict[str, str]:
        """
        Retorna as mensagens para um mÃ³dulo no idioma atual.

        A configuraÃ§Ã£o customizada em `locales.<idioma>.<module_path>` Ã© mesclada
        sobre o dicionÃ¡rio `default`.
        """
        idioma = self.get("saka.idioma_base", "pt_br")
        custom = self.get(f"locales.{idioma}.{module_path}", {})
        if not isinstance(custom, dict):
            custom = {}
        base = default.copy() if default else {}
        base.update(custom)
        return base

    def get_all(self) -> Dict[str, Any]:
        """Retorna uma cÃ³pia profunda de toda a configuraÃ§Ã£o."""
        with self._thread_lock:
            return copy.deepcopy(self._data)

    # -------------------------------------------------------------------------
    # Acesso por atributo ou item
    # -------------------------------------------------------------------------
    def __getattr__(self, item: str) -> Any:
        value = self.get(item)
        if value is None:
            raise AttributeError(f"ConfiguraÃ§Ã£o raiz '{item}' nÃ£o existe ou falhou ao carregar.")
        return value

    def __getitem__(self, key: str) -> Any:
        value = self.get(key)
        if value is None:
            raise KeyError(f"Chave de configuraÃ§Ã£o '{key}' nÃ£o encontrada.")
        return value

    # -------------------------------------------------------------------------
    # Modificacao e salvamento
    # -------------------------------------------------------------------------
    def set(self, dot_path: str, value: Any) -> None:
        """Define um valor na configuraÃ§Ã£o (em memÃ³ria)."""
        file_key, inner_path = self._resolve_path(dot_path)
        with self._thread_lock:
            if file_key not in self._data:
                self._data[file_key] = {} if inner_path else value
            if not inner_path:
                self._data[file_key] = value
                return
            keys = inner_path.split(".")
            current = self._data[file_key]
            for key in keys[:-1]:
                if key in current and not isinstance(current[key], dict):
                    current[key] = {}
                elif key not in current:
                    current[key] = {}
                current = current[key]
            current[keys[-1]] = value

    def __setitem__(self, key: str, value: Any) -> None:
        self.set(key, value)

    async def save(self, file_dot_path: str) -> bool:
        """Salva um arquivo de configuraÃ§Ã£o de forma assÃ­ncrona."""
        # Se a chave nÃ£o estiver mapeada, cria um caminho padrÃ£o
        if file_dot_path not in self._file_map:
            parts = file_dot_path.split(".")
            new_path = self._config_dir.joinpath(*parts).with_suffix(".json")
            self._file_map[file_dot_path] = new_path

        if file_dot_path not in self._locks:
            self._locks[file_dot_path] = asyncio.Lock()

        async with self._locks[file_dot_path]:
            return await asyncio.to_thread(self._sync_save, file_dot_path)

    def _sync_save(self, file_dot_path: str) -> bool:
        """Executa a gravaÃ§Ã£o em disco com escrita atÃ´mica e lock entre processos."""
        file_path = self._file_map[file_dot_path]
        data = self.get(file_dot_path)
        current_hash = self._generate_hash(data)

        # Se nada mudou, nÃ£o grava
        if self._content_hashes.get(file_dot_path) == current_hash:
            return True

        suffix = file_path.suffix.lower()
        file_path.parent.mkdir(parents=True, exist_ok=True)

        # Lock entre processos (opcional)
        lock = None
        if FILELOCK_AVAILABLE:
            lock_path = str(file_path) + ".lock"
            lock = FileLock(lock_path, timeout=10)
            try:
                lock.acquire()
            except Timeout:
                logger.error("Timeout ao adquirir lock para %s", file_path)
                return False

        try:
            self._atomic_write(file_path, data, suffix)
            self._content_hashes[file_dot_path] = current_hash
            return True
        except Exception as e:
            logger.error("Erro ao salvar %s: %s", file_path.name, e)
            return False
        finally:
            if lock and lock.is_locked:
                lock.release()

    @staticmethod
    def _atomic_write(file_path: Path, data: Any, suffix: str) -> None:
        """Escreve dados em arquivo temporÃ¡rio e substitui atomicamente."""
        fd, tmp_path = tempfile.mkstemp(dir=file_path.parent, suffix=suffix)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                if suffix == ".json":
                    json.dump(data, f, indent=4, ensure_ascii=False)
                elif suffix in (".yaml", ".yml"):
                    yaml.dump(data, f, allow_unicode=True, default_flow_style=False)
                elif suffix == ".toml":
                    if tomli_w is None:
                        raise RuntimeError("tomli_w nÃ£o estÃ¡ instalado para salvar TOML.")
                    # tomli_w exige modo binÃ¡rio
                    with os.fdopen(fd, "wb") as fb:
                        tomli_w.dump(data, fb)
                elif suffix == ".txt":
                    if isinstance(data, list):
                        f.write("\n".join(str(item) for item in data) + "\n")
                    else:
                        f.write(str(data))
                else:
                    raise ValueError(f"Formato nÃ£o suportado: {suffix}")
            os.replace(tmp_path, file_path)
        except Exception:
            # Remove o temporÃ¡rio em caso de erro
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            raise

    async def save_all(self) -> None:
        """Salva todas as configuraÃ§Ãµes mapeadas."""
        tasks = [self.save(key) for key in self._file_map]
        if tasks:
            await asyncio.gather(*tasks)

    # -------------------------------------------------------------------------
    # Watchdog / Hot reload
    # -------------------------------------------------------------------------
    def start_watchdog(self) -> None:
        """Inicia o monitoramento de alteraÃ§Ãµes nos arquivos de configuraÃ§Ã£o."""
        if not WATCHDOG_AVAILABLE or self._observer is not None:
            return

        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            logger.error("Watchdog precisa ser iniciado de dentro de uma corrotina.")
            return

        class _ConfigWatchdogHandler(FileSystemEventHandler):
            def __init__(self, bot_config: "BotConfig", loop: asyncio.AbstractEventLoop):
                self.bot_config = bot_config
                self.loop = loop

            def _schedule(self, file_path: Path) -> None:
                # Debounce: cancela timer anterior e agenda novo
                key = str(file_path)
                if key in self.bot_config._watchdog_timers:
                    self.bot_config._watchdog_timers[key].cancel()
                timer = threading.Timer(0.5, self._process, args=(file_path,))
                timer.daemon = True
                self.bot_config._watchdog_timers[key] = timer
                timer.start()

            def _process(self, file_path: Path) -> None:
                if file_path.exists():
                    self.bot_config._process_file(file_path)
                else:
                    self.bot_config._remove_file(file_path)

            def on_modified(self, event):
                if not event.is_directory:
                    self._schedule(Path(event.src_path))

            def on_created(self, event):
                if not event.is_directory:
                    self._schedule(Path(event.src_path))

            def on_deleted(self, event):
                if not event.is_directory:
                    self._schedule(Path(event.src_path))

            def on_moved(self, event):
                if not event.is_directory:
                    self._schedule(Path(event.dest_path))

        handler = _ConfigWatchdogHandler(self, loop)
        self._observer = Observer()
        self._observer.schedule(handler, str(self._config_dir), recursive=True)
        self._observer.start()
        logger.info("Watchdog ativado para %s", self._config_dir)

    def stop_watchdog(self) -> None:
        """Para o monitoramento de arquivos."""
        if self._observer is not None:
            self._observer.stop()
            self._observer.join()
            self._observer = None
            # Cancela timers pendentes
            for timer in self._watchdog_timers.values():
                timer.cancel()
            self._watchdog_timers.clear()

    # -------------------------------------------------------------------------
    # Recarregamento
    # -------------------------------------------------------------------------
    async def reload(self) -> None:
        """Recarrega toda a configuraÃ§Ã£o do disco."""
        with self._thread_lock:
            self._data.clear()
            self._file_map.clear()
            self._content_hashes.clear()
        await asyncio.to_thread(self._load_all_configs)

    # -------------------------------------------------------------------------
    # Listeners (notificaÃ§Ãµes de mudanÃ§a)
    # -------------------------------------------------------------------------
    def subscribe(self, callback: Callable[[str, Any], None]) -> None:
        """
        Registra uma funÃ§Ã£o para ser chamada quando uma configuraÃ§Ã£o Ã© alterada.
        A funÃ§Ã£o recebe (dot_key, novo_valor). Se o arquivo for removido,
        novo_valor serÃ¡ None.
        """
        self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[str, Any], None]) -> None:
        """Remove um listener registrado."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify_listeners(self, dot_key: str, value: Any) -> None:
        for cb in self._listeners:
            try:
                cb(dot_key, value)
            except Exception:
                logger.exception("Erro em listener de configuraÃ§Ã£o para %s", dot_key)

# -------------------------------------------------------------------------
    # Motor interno
    # -------------------------------------------------------------------------
    @staticmethod
    def _generate_hash(data: Any) -> str:
        """Gera um hash determinÃ­stico para detecÃ§Ã£o de mudanÃ§as."""
        try:
            stable_str = json.dumps(data, sort_keys=True, ensure_ascii=True, default=str)
            return hashlib.md5(stable_str.encode()).hexdigest()
        except Exception:
            return hashlib.md5(str(type(data)).encode()).hexdigest()

    @staticmethod
    def _sanitize_name(name: str) -> str:
        """Normaliza um nome de arquivo/diretÃ³rio para uso como chave."""
        base_name = re.sub(r"[^a-z0-9_]", "", re.sub(r"[\s\-]+", "_", name.lower()))
        if not base_name:
            base_name = "unnamed"
        if base_name[0].isdigit():
            base_name = f"config_{base_name}"
        return base_name

    def _get_path_parts(self, file_path: Path) -> List[str]:
        """Retorna as partes sanitizadas do caminho relativo."""
        rel_path = file_path.relative_to(self._config_dir)
        parts = [self._sanitize_name(part) for part in rel_path.parent.parts]
        parts.append(self._sanitize_name(file_path.stem))
        return [p for p in parts if p]

    def _load_all_configs(self) -> None:
        """Varre o diretÃ³rio e carrega todos os arquivos suportados."""
        supported_extensions = {".txt", ".json", ".yaml", ".yml", ".toml"}

        for root, dirs, files in os.walk(self._config_dir):
            dirs[:] = [d for d in dirs if d not in self._exclude_dirs and not d.startswith(".")]

            for file_name in files:
                if file_name in self._exclude_files or file_name.lower().startswith(self._exclude_prefixes):
                    continue

                file_path = Path(root) / file_name
                if file_path.suffix.lower() not in supported_extensions:
                    continue

                self._process_file(file_path)

    def _process_file(self, file_path: Path) -> None:
        """Carrega ou atualiza um Ãºnico arquivo de configuraÃ§Ã£o."""
        try:
            raw_content = file_path.read_text(encoding="utf-8").strip()
            if not raw_content:
                return

            suffix = file_path.suffix.lower()
            content_data = None
            if suffix == ".txt":
                content_data = raw_content
            elif suffix == ".json":
                content_data = json.loads(raw_content)
            elif suffix in (".yaml", ".yml"):
                content_data = yaml.safe_load(raw_content)
            elif suffix == ".toml":
                if tomllib is None:
                    logger.error("tomllib nÃ£o disponÃ­vel para ler TOML.")
                    return
                content_data = tomllib.loads(raw_content)
            else:
                return

            # Gera chave Ãºnica
            parts = self._get_path_parts(file_path)
            dot_key = ".".join(parts)

            # Detecta colisÃ£o e ajusta se necessÃ¡rio
            with self._thread_lock:
                if dot_key in self._data and self._file_map.get(dot_key) != file_path:
                    # ColisÃ£o: adiciona hash curto do caminho relativo
                    rel_str = str(file_path.relative_to(self._config_dir))
                    hash_suffix = hashlib.md5(rel_str.encode()).hexdigest()[:6]
                    dot_key = f"{dot_key}_{hash_suffix}"
                    logger.warning("ColisÃ£o de chave para %s. Usando chave alternativa: %s", file_path, dot_key)

                new_hash = self._generate_hash(content_data)
                if self._content_hashes.get(dot_key) == new_hash:
                    return

                self._data[dot_key] = content_data
                self._file_map[dot_key] = file_path
                self._content_hashes[dot_key] = new_hash

            logger.debug("ConfiguraÃ§Ã£o atualizada: '%s'", dot_key)
            self._notify_listeners(dot_key, content_data)

        except (json.JSONDecodeError, yaml.YAMLError) as e:
            logger.error("Erro de sintaxe no arquivo %s (versÃ£o anterior mantida): %s", file_path.name, e)
        except Exception as e:
            logger.error("Erro crÃ­tico ao ler %s: %s", file_path, e)

    def _remove_file(self, file_path: Path) -> None:
        """Remove um arquivo da configuraÃ§Ã£o em memÃ³ria quando ele Ã© apagado."""
        with self._thread_lock:
            for key, mapped_path in list(self._file_map.items()):
                if mapped_path == file_path:
                    del self._file_map[key]
                    del self._data[key]
                    self._content_hashes.pop(key, None)
                    logger.debug("ConfiguraÃ§Ã£o removida: '%s'", key)
                    self._notify_listeners(key, None)
                    break

# Instancia global
bot_config = BotConfig()