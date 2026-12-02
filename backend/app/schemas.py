"""Pydantic response/request models.

Field names use camelCase aliases so the JSON payloads match the TypeScript
interfaces consumed by the frontend (see src/types/index.ts).
"""
from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class CamelModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class HealthResponse(CamelModel):
    status: str = "ok"
    service: str
    version: str
    environment: str
    documents: int
    chunks: int
    embedding_provider: str = Field(alias="embeddingProvider")
    gemini_model: str = Field(alias="geminiModel")
    r2_configured: bool = Field(alias="r2Configured")


class DocumentItem(CamelModel):
    id: str
    file_name: str = Field(alias="fileName")
    source_key: str = Field(alias="sourceKey")
    content_type: str = Field(alias="contentType")
    chunk_count: int = Field(alias="chunkCount")
    status: str
    created_at_utc: str = Field(alias="createdAtUtc")


class UploadResponse(CamelModel):
    id: str
    file_name: str = Field(alias="fileName")
    chunks: int
    status: str


class ChatHistoryTurn(CamelModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(CamelModel):
    message: str
    history: List[ChatHistoryTurn] = Field(default_factory=list)


class ChatSource(CamelModel):
    file_name: str = Field(alias="fileName")
    source_key: str = Field(alias="sourceKey")
    page_or_section: str = Field(alias="pageOrSection")
    score: float


class ChatResponse(CamelModel):
    answer: str
    sources: List[ChatSource]
    confidence: str = "unknown"


class R2Object(CamelModel):
    key: str
    size: int
    last_modified: Optional[str] = Field(default=None, alias="lastModified")
    e_tag: Optional[str] = Field(default=None, alias="eTag")


class R2ListResponse(CamelModel):
    count: int
    data: List[R2Object]


class IngestZipResponse(CamelModel):
    key: str
    processed: int
    skipped: int
    chunks: int


class IngestObjectResponse(CamelModel):
    key: str
    file_name: str = Field(alias="fileName")
    chunks: int
    status: str


class IngestAllResponse(CamelModel):
    total_objects: int = Field(alias="totalObjects")
    processed: int
    skipped: int
    chunks: int
    failed: List[str]


class SearchRequest(CamelModel):
    query: str
    top_k: int = Field(default=10, alias="topK")


class SearchResponse(CamelModel):
    query: str
    results: List[ChatSource]
    count: int


class KBStatsResponse(CamelModel):
    documents: int
    chunks: int
    ready: bool
    coverage: str


class FindingItem(CamelModel):
    finding_ref: str = Field(alias="findingRef")
    file_name: str = Field(alias="fileName")
    section: str
    title: str
    substance: str
    status: str
    priority: str
    summary: str


class FindingsResponse(CamelModel):
    count: int
    data: List[FindingItem]
