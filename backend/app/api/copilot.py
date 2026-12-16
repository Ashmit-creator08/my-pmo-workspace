from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.models.copilot import (
    CopilotAskRequest,
    CopilotAskResponse,
    CopilotConversationListResponse,
    CopilotConversationOut,
    CopilotMessageListResponse,
    CreateConversationRequest,
)
from app.services import conversation_service, copilot_orchestrator

router = APIRouter(prefix="/copilot", tags=["copilot"])


@router.get("/suggestions")
def suggested_questions(
    project_id: UUID | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, list[str]]:
    _ = user  # auth required
    base = [
        "What is the current project health?",
        "Which tasks are open or overdue?",
        "What critical RAID items are open?",
        "Summarise outstanding POs and invoices",
        "What go-live date is in the SOW?",
        "What decisions were recorded in the meeting minutes?",
    ]
    if project_id is None:
        base.append("Summarise health across all my projects")
    return {"items": base}


@router.post("/conversations", response_model=CopilotConversationOut, status_code=201)
def create_conversation(
    payload: CreateConversationRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> CopilotConversationOut:
    return conversation_service.create_conversation(user, payload)


@router.get("/conversations", response_model=CopilotConversationListResponse)
def list_conversations(
    project_id: UUID | None = Query(default=None),
    user: AuthenticatedUser = Depends(get_current_user),
) -> CopilotConversationListResponse:
    items = conversation_service.list_conversations(user, project_id=project_id)
    return CopilotConversationListResponse(items=items, total=len(items))


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=CopilotMessageListResponse,
)
def list_messages(
    conversation_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
) -> CopilotMessageListResponse:
    items = conversation_service.list_messages(user, conversation_id)
    return CopilotMessageListResponse(items=items, total=len(items))


@router.post("/ask", response_model=CopilotAskResponse)
def ask_copilot(
    payload: CopilotAskRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> CopilotAskResponse:
    return copilot_orchestrator.ask(user, payload)
