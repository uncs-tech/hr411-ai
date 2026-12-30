"""Pydantic models for hr411.ai API."""
from __future__ import annotations

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ── Chat ────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    images: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    answer: str
    conversation_id: str
    message_id: Optional[str] = None
    agent_used: Optional[str] = None  # 'compliance', 'policy', 'leave', None
    model: Optional[str] = None
    sources: list[str] = Field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    iterations: int = 0
    elapsed_s: float = 0.0


# ── Auth ────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    token: str  # Microsoft or Google ID token
    provider: str = "azure_ad"  # 'azure_ad' | 'google'


class SessionInfo(BaseModel):
    user_email: str
    user_name: str
    tenant_id: str
    tenant_name: str
    role: str
    access_level: int
    expires_at: datetime


# ── Tenants ─────────────────────────────────────────────────────────

class TenantCreate(BaseModel):
    name: str
    domain: str
    state: str = "FL"
    industry: Optional[str] = None
    employee_count: int = 0
    auth_provider: str = "azure_ad"
    auth_tenant_id: Optional[str] = None
    portal_url: Optional[str] = None


class TenantInfo(BaseModel):
    id: str
    name: str
    domain: str
    state: str
    industry: Optional[str]
    employee_count: int
    auth_provider: str
    portal_url: Optional[str]
    created_at: datetime


# ── Conversations ───────────────────────────────────────────────────

class ConversationSummary(BaseModel):
    id: str
    title: str
    is_archived: bool
    created_at: datetime
    updated_at: datetime


class Message(BaseModel):
    id: str
    role: str
    content: str
    agent_used: Optional[str] = None
    created_at: datetime


class ConversationDetail(BaseModel):
    id: str
    title: str
    is_archived: bool
    messages: list[Message]
    created_at: datetime
    updated_at: datetime
