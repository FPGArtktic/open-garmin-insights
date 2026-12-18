"""Response models for the HTTP API.

The backend returns error codes and data, never translated sentences: the frontend owns every
user-visible string.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Answer of ``GET /api/health``; also used by the CI smoke test."""

    status: Literal["ok"] = "ok"
    version: str
    schema_version: int
    offline: bool
    database_ready: bool


class MetaResponse(BaseModel):
    """Everything the frontend needs on first paint."""

    version: str
    schema_version: int
    language: str
    languages: list[str]
    offline: bool
    timezone: str
    mcp_endpoint: str
    documents_dir: str
    backup_dir: str
    data_dir: str


class SettingsResponse(BaseModel):
    language: str
    offline: bool
    timezone: str
    sync_interval_hours: int
    backfill_days: int
    llm_backend: str
    llm_model: str
    llm_base_url: str
    llm_extra_instructions: str
    backup_schedule: str
    backup_dir: str
    backup_keep: int
    backup_encrypt_local: bool


class SettingsUpdate(BaseModel):
    """Every field optional: the UI sends only what changed."""

    language: Literal["en", "pl"] | None = None
    offline: bool | None = None
    timezone: str | None = None
    sync_interval_hours: int | None = Field(default=None, ge=1, le=168)
    backfill_days: int | None = Field(default=None, ge=1, le=3650)
    llm_backend: Literal["claude", "openai_compatible", "none"] | None = None
    llm_model: str | None = None
    llm_base_url: str | None = None
    llm_extra_instructions: str | None = None
    backup_schedule: Literal["off", "daily", "weekly"] | None = None
    backup_dir: str | None = None
    backup_keep: int | None = Field(default=None, ge=1, le=365)
    backup_encrypt_local: bool | None = None


class ErrorResponse(BaseModel):
    """A machine-readable code plus optional context; never a translated sentence."""

    code: str
    detail: dict[str, str] | None = None


class MealSlot(BaseModel):
    meal_slot_id: int
    name: str
    position: int
