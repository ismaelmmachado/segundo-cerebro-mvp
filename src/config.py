"""Centralized configuration for Segundo Cérebro.

Único ponto do código onde variáveis de ambiente são lidas e onde os
caminhos do projeto são resolvidos. `storage.py`, `search_index.py` e
`api/main.py` consomem este módulo (TASK-002).
"""

import os
from pathlib import Path

# Raiz do projeto (onde está a pasta brain/ por padrão).
PROJECT_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_EMBEDDER = "fake"
DEFAULT_LLM_BASE_URL = "http://localhost:4000"
DEFAULT_LLM_API_KEY = "sk-local-dev"
DEFAULT_LLM_MODEL = "omni"
DEFAULT_POSTGRES_USER = "sb_user"
DEFAULT_POSTGRES_PASSWORD = "sb_pass_dev"
DEFAULT_POSTGRES_DB = "segundo_cerebro"
DEFAULT_POSTGRES_HOST = "localhost"
DEFAULT_POSTGRES_PORT = 5432


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

def get_project_root() -> Path:
    """Raiz do projeto (sobreposta por PROJECT_ROOT, se definida)."""
    return Path(os.environ.get("PROJECT_ROOT", str(PROJECT_ROOT)))


def get_brain_dir() -> Path:
    """Diretório de dados (brain/)."""
    return Path(os.environ.get("BRAIN_DIR", str(PROJECT_ROOT / "brain")))


def get_raw_dir() -> Path:
    return get_brain_dir() / "raw"


def get_wiki_dir() -> Path:
    return get_brain_dir() / "wiki"


# ---------------------------------------------------------------------------
# Embedder
# ---------------------------------------------------------------------------

def get_embedder() -> str:
    return os.getenv("EMBEDDER", DEFAULT_EMBEDDER)


def is_sentence_transformer() -> bool:
    return get_embedder().strip().lower() == "sentence-transformer"


# ---------------------------------------------------------------------------
# LLM (compilação por LLM — TASK-005)
# ---------------------------------------------------------------------------

def get_llm_base_url() -> str:
    return os.getenv("LLM_BASE_URL", DEFAULT_LLM_BASE_URL)


def get_llm_api_key() -> str:
    return os.getenv("LLM_API_KEY", DEFAULT_LLM_API_KEY)


def get_llm_model() -> str:
    return os.getenv("LLM_MODEL", DEFAULT_LLM_MODEL)


# ---------------------------------------------------------------------------
# Postgres (pgvector — TASK-007)
# ---------------------------------------------------------------------------

def get_postgres_user() -> str:
    return os.getenv("POSTGRES_USER", DEFAULT_POSTGRES_USER)


def get_postgres_password() -> str:
    return os.getenv("POSTGRES_PASSWORD", DEFAULT_POSTGRES_PASSWORD)


def get_postgres_db() -> str:
    return os.getenv("POSTGRES_DB", DEFAULT_POSTGRES_DB)


def get_postgres_host() -> str:
    return os.getenv("POSTGRES_HOST", DEFAULT_POSTGRES_HOST)


def get_postgres_port() -> int:
    try:
        return int(os.getenv("POSTGRES_PORT", str(DEFAULT_POSTGRES_PORT)))
    except ValueError:
        return DEFAULT_POSTGRES_PORT


def get_postgres_dsn() -> str:
    """DSN de conexão Postgres a partir das variáveis POSTGRES_*."""
    return "{}:{}@{}:{}/{}".format(
        get_postgres_user(),
        get_postgres_password(),
        get_postgres_host(),
        get_postgres_port(),
        get_postgres_db(),
    )


# ---------------------------------------------------------------------------
# Misc
# ---------------------------------------------------------------------------

def get_mode() -> str:
    return os.getenv("MODE", "dev")


def ensure_dirs() -> None:
    """Criar brain/raw/, brain/wiki/ e os arquivos de índice (index.md, log.md)."""
    get_raw_dir().mkdir(parents=True, exist_ok=True)
    wiki_dir = get_wiki_dir()
    wiki_dir.mkdir(parents=True, exist_ok=True)
    (wiki_dir / "index.md").touch(exist_ok=True)
    (wiki_dir / "log.md").touch(exist_ok=True)
