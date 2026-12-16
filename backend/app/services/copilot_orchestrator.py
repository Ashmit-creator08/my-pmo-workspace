"""Copilot orchestration: route → gather structured/RAG → grounded answer."""

from __future__ import annotations

from uuid import UUID

from app.core.errors import AppError
from app.core.security import AuthenticatedUser
from app.models.copilot import (
    CopilotAskRequest,
    CopilotAskResponse,
    CopilotIntent,
    CopilotScope,
    CopilotSource,
    CreateConversationRequest,
    ProposedAction,
)
from app.models.knowledge import KnowledgeSearchRequest
from app.pipelines.candidates import UNTRUSTED_MARKERS
from app.pipelines.copilot_intent import classify_intent
from app.pipelines.copilot_llm import generate_answer
from app.services import (
    conversation_service,
    project_service,
    rag_service,
    structured_query_service,
)


def _sanitize_question(text: str) -> str:
    return UNTRUSTED_MARKERS.sub("[redacted-untrusted-instruction]", text).strip()


def ask(
    user: AuthenticatedUser,
    payload: CopilotAskRequest,
    *,
    allow_mock_embeddings: bool = False,
) -> CopilotAskResponse:
    message = _sanitize_question(payload.message)
    if not message:
        raise AppError("empty_message", "Message is required", status_code=400)

    # Resolve conversation + project scope
    conversation = None
    project_id = payload.project_id
    scope = payload.scope

    if payload.conversation_id:
        conversation = conversation_service.get_conversation(
            user,
            payload.conversation_id,
        )
        if conversation.project_id and project_id is None:
            project_id = conversation.project_id
        scope = conversation.scope

    if scope == CopilotScope.PROJECT and project_id is not None:
        project_service.assert_project_owned(user, project_id)
    elif scope == CopilotScope.PROJECT and project_id is None and not conversation:
        # Ambiguous unless all-projects
        pass
    elif scope == CopilotScope.ALL_PROJECTS:
        project_id = None

    if conversation is None:
        conversation = conversation_service.create_conversation(
            user,
            CreateConversationRequest(
                project_id=project_id,
                scope=scope,
                title=message[:80],
            ),
        )

    route = classify_intent(
        message,
        has_project_scope=project_id is not None or scope == CopilotScope.ALL_PROJECTS,
    )

    # Ambiguous single-project reference without selection
    if (
        scope == CopilotScope.PROJECT
        and project_id is None
        and route.intent
        not in {CopilotIntent.OUT_OF_SCOPE, CopilotIntent.MUTATION_PROPOSAL}
    ):
        route_intent = CopilotIntent.AMBIGUOUS
    else:
        route_intent = route.intent

    user_message = conversation_service.add_message(
        user,
        conversation_id=conversation.id,
        role="user",
        content=message,
        intent=route_intent.value,
    )

    sources: list[CopilotSource] = []
    missing: list[str] = []
    proposed: list[ProposedAction] = []
    structured_payload = None
    rag_hits: list[dict] = []
    used_structured = False
    used_rag = False

    if route_intent == CopilotIntent.OUT_OF_SCOPE:
        missing.append("Out-of-scope request — no PMO evidence gathered")
    elif route_intent == CopilotIntent.AMBIGUOUS:
        missing.append("Project selection is required or ambiguous")
    elif route_intent == CopilotIntent.MUTATION_PROPOSAL:
        proposed.append(
            ProposedAction(
                action_type="confirm_required",
                summary=(
                    "Requested change was not applied. Confirm via the normal "
                    "task/RAID/invoice UI or APIs."
                ),
                payload={"original_request": message[:500]},
                requires_confirmation=True,
            ),
        )
    else:
        # Structured gather
        if route.structured_needs and route_intent in {
            CopilotIntent.STRUCTURED,
            CopilotIntent.MIXED,
        }:
            used_structured = True
            try:
                structured_payload = structured_query_service.gather_structured(
                    user,
                    project_id=project_id,
                    needs=route.structured_needs,
                )
                sources.append(
                    CopilotSource(
                        kind="structured",
                        label="Structured project database",
                        detail=", ".join(sorted(route.structured_needs)),
                        project_id=project_id,
                    ),
                )
                _check_structured_gaps(structured_payload, route.structured_needs, missing)
            except Exception as exc:  # noqa: BLE001
                missing.append(f"Structured query failed: {exc}")

        # RAG gather — never cross project
        if route.use_rag and route_intent in {
            CopilotIntent.DOCUMENT,
            CopilotIntent.MIXED,
        }:
            used_rag = True
            if scope == CopilotScope.ALL_PROJECTS:
                projects = project_service.list_projects(user, include_archived=False)
                for project in projects:
                    hits = _retrieve_for_project(
                        user,
                        project.id,
                        message,
                        allow_mock_embeddings=allow_mock_embeddings,
                    )
                    rag_hits.extend(hits)
            elif project_id is not None:
                rag_hits = _retrieve_for_project(
                    user,
                    project_id,
                    message,
                    allow_mock_embeddings=allow_mock_embeddings,
                )
            else:
                missing.append("Cannot run document search without a project scope")

            if not rag_hits:
                missing.append(
                    "No matching passages found in indexed documents for the selected scope",
                )
            for hit in rag_hits:
                sources.append(
                    CopilotSource(
                        kind="document",
                        label=hit["filename"],
                        detail=hit.get("preview"),
                        document_id=UUID(hit["document_id"]) if hit.get("document_id") else None,
                        filename=hit.get("filename"),
                        locator=hit.get("locator"),
                        project_id=UUID(hit["project_id"]) if hit.get("project_id") else None,
                    ),
                )

    answer = generate_answer(
        question=message,
        structured=structured_payload,
        rag_hits=rag_hits,
        missing=missing,
        intent=route_intent.value,
    )

    assistant = conversation_service.add_message(
        user,
        conversation_id=conversation.id,
        role="assistant",
        content=answer,
        intent=route_intent.value,
        sources=sources,
        missing_information=missing,
        proposed_actions=proposed,
    )

    conversation = conversation_service.get_conversation(user, conversation.id)
    return CopilotAskResponse(
        conversation=conversation,
        user_message=user_message,
        assistant_message=assistant,
        intent=route_intent,
        used_structured=used_structured,
        used_rag=used_rag,
    )


def _retrieve_for_project(
    user: AuthenticatedUser,
    project_id: UUID,
    query: str,
    *,
    allow_mock_embeddings: bool,
) -> list[dict]:
    # Ownership enforced inside rag_service.retrieve
    response = rag_service.retrieve(
        user,
        KnowledgeSearchRequest(project_id=project_id, query=query, k=5),
        allow_mock_embeddings=allow_mock_embeddings,
    )
    hits: list[dict] = []
    for hit in response.hits:
        # Hard isolation
        if hit.project_id != project_id:
            continue
        hits.append(
            {
                "document_id": str(hit.document_id),
                "project_id": str(hit.project_id),
                "filename": hit.citation.filename,
                "locator": hit.citation.locator,
                "preview": hit.content_preview,
                "score": hit.score,
            },
        )
    return hits


def _check_structured_gaps(
    payload: dict,
    needs: set[str],
    missing: list[str],
) -> None:
    if "health" in needs:
        projects = (payload.get("health") or {}).get("projects") or []
        if not projects:
            missing.append("No project health records found in scope")
    if "tasks" in needs:
        tasks = payload.get("tasks") or {}
        if tasks.get("open_count", 0) == 0 and tasks.get("overdue_count", 0) == 0:
            missing.append("No open or overdue tasks recorded in scope")
    if "raid" in needs:
        raid = payload.get("raid") or {}
        if raid.get("critical_count", 0) == 0:
            missing.append("No critical open RAID items recorded in scope")
    if "commercial" in needs:
        commercial = payload.get("commercial") or {}
        if not commercial.get("purchase_orders") and not commercial.get("invoices"):
            missing.append("No PO/invoice records found in scope")
