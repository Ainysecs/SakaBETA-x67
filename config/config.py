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
    """Carregador dinâmico, seguro e gerenciador de estado para configurações (Versão 3.0 - Dot Notation)."""

    def __init__(self, config_path: str | Path | None = None) -> None:
        current_dir = Path(__file__).resolve().parent

        self._config_dir = Path(config_path).resolve() if config_path else current_dir

        self._exclude_files = {"config.py"}
        self._exclude_prefixes = (".", "secret", "credential") 
        self._exclude_dirs = {".git", ".venv", "__pycache__", "venv", "env"}

        # Agora os dados formam uma árvore complexa (dicionários dentro de dicionários)
        self._data: dict[str, Any] = {}
        # O file_map guarda o caminho de notação de ponto até o arquivo base (ex: "locales.pt_br.admin.reload")
        self._file_map: dict[str, Path] = {} 

        if not self._config_dir.exists() or not self._config_dir.is_dir():
            logger.error(f"❌ Diretório de configuração não encontrado ou inválido: {self._config_dir}")
            return

        self._load_all_configs()

    # =================================================================
    # ACESSO E LEITURA (Dot Notation)
    # =================================================================
    def get(self, dot_path: str, default: Any = None) -> Any:
        """
        Busca um valor navegando pelas pastas e chaves usando pontos.
        Ex: bot_config.get("locales.pt_br.admin.reload.all_success")
        """
        keys = dot_path.split('.')
        current = self._data

        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return default

        return copy.deepcopy(current) if isinstance(current, (dict, list, set)) else current

    def __getattr__(self, item: str) -> Any:
        """Fallback para acessar o primeiro nível (ex: bot_config.locales)."""
        if item in self._data:
            value = self._data[item]
            return copy.deepcopy(value) if isinstance(value, (dict, list, set)) else value
        raise AttributeError(f"Configuração raiz '{item}' não existe ou falhou ao carregar.")

    def get_all(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)

    # =================================================================
    # MODIFICAÇÃO E SALVAMENTO
    # =================================================================
    def set(self, dot_path: str, value: Any) -> None:
        """
        Atualiza o valor de uma configuração na memória criando o caminho se não existir.
        Ex: bot_config.set("config_geral.prefixo", "!")
        """
        keys = dot_path.split('.')
        current = self._data

        for key in keys[:-1]:
            if key not in current or not isinstance(current[key], dict):
                current[key] = {}
            current = current[key]

        current[keys[-1]] = value

    def save(self, file_dot_path: str) -> bool:
        """
        Salva o arquivo inteiro no disco baseado na sua chave de arquivo.
        Ex: bot_config.save("locales.pt_br.admin.reload")
        """
        if file_dot_path not in self._file_map:
            logger.error(f"❌ Não é possível salvar '{file_dot_path}'. O sistema não mapeou um arquivo para este caminho.")
            return False

        file_path = self._file_map[file_dot_path]
        data_to_save = self.get(file_dot_path)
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
        """Salva todas as configurações mapeadas no disco."""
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

    def _get_path_parts(self, file_path: Path) -> list[str]:
        """Extrai as pastas e o nome do arquivo em uma lista limpa."""
        rel_path = file_path.relative_to(self._config_dir)
        parts = [self._sanitize_name(part) for part in rel_path.parent.parts]
        parts.append(self._sanitize_name(file_path.stem))
        return [p for p in parts if p]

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

            self._process_file(file_path)

    def _process_file(self, file_path: Path) -> None:
        try:
            raw_content = file_path.read_text(encoding="utf-8").strip()
            if not raw_content:
                logger.warning(f"⚠️ Arquivo vazio ignorado: {file_path.relative_to(self._config_dir)}")
                return

            suffix = file_path.suffix.lower()
            content_data = None

            if suffix == '.txt':
                content_data = [line.strip() for line in raw_content.splitlines() if line.strip()]
            elif suffix == '.json':
                content_data = json.loads(raw_content)
            elif suffix in ('.yaml', '.yml'):
                content_data = yaml.safe_load(raw_content)
            elif suffix == '.toml':
                if tomllib is None:
                    logger.error(f"❌ 'tomllib' ausente. Impossível ler {file_path.name}.")
                    return
                content_data = tomllib.loads(raw_content)

            # Injeta os dados na árvore baseada no caminho de pastas
            parts = self._get_path_parts(file_path)
            dot_key = ".".join(parts)
            
            if dot_key in self._file_map:
                logger.warning(f"⚠️ Conflito resolvido: '{dot_key}' já existe. '{file_path.name}' sobrescreveu os dados.")

            current = self._data
            for part in parts[:-1]:
                if part not in current or not isinstance(current[part], dict):
                    current[part] = {}
                current = current[part]
            
            current[parts[-1]] = content_data
            self._file_map[dot_key] = file_path

            logger.debug(f"✅ Carregado: {file_path.relative_to(self._config_dir)} -> {dot_key}")

        except UnicodeDecodeError:
            logger.error(f"❌ Erro de codificação (UTF-8 inválido) no arquivo: {file_path}")
        except (json.JSONDecodeError, yaml.YAMLError) as e:
            logger.error(f"❌ Erro de sintaxe no arquivo {file_path}: {e}")
        except Exception as e:
            logger.error(f"❌ Erro crítico ao ler {file_path}: {e.__class__.__name__}: {e}")

bot_config = BotConfig()
