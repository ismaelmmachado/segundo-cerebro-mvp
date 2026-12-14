"""Schemas Pydantic v2 para a API do Segundo Cérebro MVP."""

from typing import Any
from pydantic import BaseModel, Field, field_validator


class SourceEnum(str):
    """Fontes válidas para resultados de busca."""
    RAW = "raw"
    WIKI = "wiki"


def _validate_content_not_blank(v: str) -> str:
    """content vazio ou só espaços é inválido (spec E1)."""
    if not v.strip():
        raise ValueError("content não pode ser vazio ou só espaços")
    return v


class CaptureRequest(BaseModel):
    """Requisição para capturar uma nota bruta."""
    content: str = Field(..., min_length=1, description="Conteúdo da nota em Markdown")
    title: str = Field(default="", description="Título opcional da nota")
    tags: list[str] = Field(default=[], description="Lista de tags")

    @field_validator("content")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        return _validate_content_not_blank(v)


class CaptureResponse(BaseModel):
    """Resposta de uma captura bem-sucedida."""
    id: str = Field(..., description="ID único da nota capturada")
    created_at: str = Field(..., description="Timestamp de criação (ISO 8601)")
    file_path: str = Field(..., description="Caminho do arquivo salvo")
    source: str = Field(default="capture", description="Origem da captura")
    tags: list[str] = Field(default=[], description="Tags associadas")


class WikiPage(BaseModel):
    """Uma página da wiki."""
    path: str = Field(..., description="Caminho/arquivo da página")
    content: str = Field(..., description="Conteúdo Markdown da página")
    metadata: dict[str, Any] = Field(default={}, description="Metadados da página")


class WikiIndex(BaseModel):
    """Índice da wiki com lista de páginas."""
    pages: list[dict[str, Any]] = Field(default=[], description="Lista de páginas wiki")
    index_content: str = Field(default="", description="Conteúdo do index.md")


class SearchResult(BaseModel):
    """Resultado de busca textual."""
    source: str = Field(..., description="Origem do resultado: 'raw' ou 'wiki'")
    path: str = Field(..., description="Caminho do arquivo encontrado")
    snippet: str = Field(default="", description="Trecho com o match")
    matched_terms: list[str] = Field(default=[], description="Termos que fizeram match")
    score: float = Field(default=0.0, description="Score de relevância do ranking")

    @field_validator("source")
    @classmethod
    def validate_source(cls, v: str) -> str:
        if v not in ("raw", "wiki"):
            raise ValueError("source deve ser 'raw' ou 'wiki'")
        return v


class WikiPageRequest(BaseModel):
    """Requisição para criar/atualizar uma página wiki."""
    content: str = Field(..., min_length=1, description="Conteúdo Markdown da página")
    summary: str = Field(default="", description="Resumo da alteração")
    expected_sha256: str | None = Field(
        default=None,
        description="SHA-256 esperado (concorrência otimista TASK-008): se diverge do conteúdo atual, a edição retorna 409",
    )

    @field_validator("content")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        return _validate_content_not_blank(v)
