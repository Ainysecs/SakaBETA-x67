import asyncio
import copy
import json
import logging
import re
import tomllib
from pathlib import Path
from typing import Any, TypeVar

import yaml

try:
    import tomli_w
except ImportError:
    tomli_w = None

logger = logging.getLogger('saka.config')

# TypeVar permite que o IntelliSense saiba qual tipo de dado o .get() vai retornar
T = TypeVar('T')

class BotConfig:
    def __init__(self, config_path: str | Path | None = None) -> None:
        current_dir = Path(__file__).resolve().parent

        self._config_dir = Path(config_path).resolve() if config_path else current_dir

        self._exclude_files = {"config.py"}
        self._exclude_prefixes = (".", "secret", "credential") 
        self._exclude_dirs = {".git", ".venv", "__pycache__", "venv", "env"}

        self._data: dict[str, Any] = {}
        self._file_map: dict[str, Path] = {} 
        
        # Lock individual por arquivo para evitar corrupção de dados por concorrência
        self._locks: dict[str, asyncio.Lock] = {}

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado ou inválido: {self._config_dir}")
            return

        # A primeira carga acontece de forma síncrona (ideal para o startup rápido do Docker)
        self._load_all_configs()

    # =================================================================
    #                     ACESSO E LEITURA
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
        """Salva um arquivo específico de forma assíncrona, usando locks por arquivo."""
        if file_dot_path not in self._file_map:
            logger.error(f"❌ Não é possível salvar '{file_dot_path}'. Caminho não mapeado no sistema.")
            return False

        if file_dot_path not in self._locks:
            self._locks[file_dot_path] = asyncio.Lock()

        # Garante que apenas uma operação de escrita ocorra por vez NESTE arquivo
        async with self._locks[file_dot_path]:
            # Joga o I/O pesado de disco para uma thread separada, liberando o Event Loop
            return await asyncio.to_thread(self._sync_save, file_dot_path)

    def _sync_save(self, file_dot_path: str) -> bool:
        """Motor síncrono interno de salvamento. Não chame diretamente."""
        file_path = self._file_map[file_dot_path]
        data_to_save = self.get(file_dot_path)
        suffix = file_path.suffix.lower()

        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            # Uso de Pattern Matching (match/case) para máxima legibilidade e performance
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
                        logger.error("❌ 'tomli_w' ausente. Instale com 'pip install tomli-w'.")
                        return False
                    with open(file_path, "wb") as f:
                        tomli_w.dump(data_to_save, f)
                case _:
                    logger.error(f"❌ Formato não suportado para salvamento: {suffix}")
                    return False

            logger.debug(f"💾 Sucesso ao salvar: {file_path.relative_to(self._config_dir)}")
            return True

        except Exception as e:
            logger.error(f"❌ Erro ao salvar {file_path.name}: {e}", exc_info=True)
            return False

    async def save_all(self) -> None:
        """Salva todas as configurações ativas simultaneamente."""
        logger.info("💾 Salvando todas as configurações no disco de forma paralela...")
        tasks = [self.save(key) for key in self._file_map]
        await asyncio.gather(*tasks)

    # =================================================================
    #                         MOTOR INTERNO
    # =================================================================
    async def reload(self) -> None:
        """Recarrega os arquivos do disco sem bloquear o bot."""
        logger.info("🔄 Recarregando configurações na memória...")
        self._data.clear()
        self._file_map.clear()
        self._locks.clear()
        await asyncio.to_thread(self._load_all_configs)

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
        try:
            raw_content = file_path.read_text(encoding="utf-8").strip()
            if not raw_content:
                logger.warning(f"⚠️ Arquivo vazio ignorado: {file_path.relative_to(self._config_dir)}")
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

            if dot_key in self._file_map:
                logger.warning(f"⚠️ Conflito resolvido: '{dot_key}' sobrescreveu os dados de um arquivo anterior.")

            current = self._data
            for part in parts[:-1]:
                if part not in current or not isinstance(current[part], dict):
                    current[part] = {}
                current = current[part]

            current[parts[-1]] = content_data
            self._file_map[dot_key] = file_path

        except UnicodeDecodeError:
            logger.error(f"❌ Erro de codificação (UTF-8 inválido) no arquivo: {file_path}")
        except (json.JSONDecodeError, yaml.YAMLError) as e:
            logger.error(f"❌ Erro de sintaxe no arquivo {file_path}: {e}")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao ler {file_path}: {e}", exc_info=True)
