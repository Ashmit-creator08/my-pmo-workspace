from datetime import datetime
from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class CopilotScope(str, Enum):
    PROJECT = "project"
    ALL_PROJECTS = "all_projects"


class CopilotIntent(str, Enum):
    STRUCTURED = "structured"
    DOCUMENT = "document"
    MIXED = "mixed"
    MUTATION_PROPOSAL = "mutation_proposal"
    OUT_OF_SCOPE = "out_of_scope"
    AMBIGUOUS = "ambiguous"


class CopilotSource(BaseModel):
    kind: str  # structured | document
    label: str
    detail: str | None = None
    document_id: UUID | None = None
    filename: str | None = None
    locator: str | None = None
    project_id: UUID | None = None


class ProposedAction(BaseModel):
    action_type: str
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
    requires_confirmation: bool = True


class CopilotMessageOut(BaseModel):
    id: UUID
    conversation_id: UUID
    role: str
    content: str
    intent: str | None = None
    sources: list[CopilotSource] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    proposed_actions: list[ProposedAction] = Field(default_factory=list)
    created_at: datetime | None = None


class CopilotConversationOut(BaseModel):
    id: UUID
    owner_id: UUID
    project_id: UUID | None = None
    title: str | None = None
    scope: CopilotScope = CopilotScope.PROJECT
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CopilotConversationListResponse(BaseModel):
    items: list[CopilotConversationOut]
    total: int


class CopilotMessageListResponse(BaseModel):
    items: list[CopilotMessageOut]
    total: int


class CreateConversationRequest(BaseModel):
    project_id: UUID | None = None
    scope: CopilotScope = CopilotScope.PROJECT
    title: str | None = Field(default=None, max_length=200)


class CopilotAskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: UUID | None = None
    project_id: UUID | None = None
    scope: CopilotScope = CopilotScope.PROJECT


class CopilotAskResponse(BaseModel):
    conversation: CopilotConversationOut
    user_message: CopilotMessageOut
    assistant_message: CopilotMessageOut
    intent: CopilotIntent
    used_structured: bool
    used_rag: bool
