"""Testes de entrega (TASK-001): requirements.txt, .env.example, README e .gitignore."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _read(name: str) -> str:
    return (PROJECT_ROOT / name).read_text(encoding="utf-8")


def test_requirements_declares_real_dependencies():
    """requirements.txt deve declarar as deps usadas pelo código e pela Fase 2."""
    content = _read("requirements.txt")
    for dep in [
        "fastapi",
        "uvicorn",
        "pydantic",
        "pytest",
        "pytest-mock",
        "pyyaml",
        "sentence-transformers",
        "openai",
        "unidecode",
    ]:
        assert dep in content, f"{dep} não declarado em requirements.txt"


def test_env_example_documents_embedder_and_postgres():
    """.env.example deve documentar EMBEDDER e as variáveis POSTGRES_*."""
    content = _read(".env.example")
    for var in ["EMBEDDER", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB"]:
        assert var in content, f"{var} não documentado em .env.example"


def test_readme_reflects_real_endpoints_and_honest_status():
    """README deve listar os endpoints reais e o status honesto (MCP/LLM/pgvector)."""
    content = _read("README.md")
    assert "/search/reindex" in content
    assert "mode=bm25" in content
    assert "não implementado" in content.lower()


def test_gitignore_ignores_data_and_cache():
    """.gitignore deve ignorar brain/ e __pycache__."""
    content = _read(".gitignore")
    assert "brain/" in content
    assert "__pycache__" in content
