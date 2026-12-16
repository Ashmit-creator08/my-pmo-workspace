from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.core.security import AuthenticatedUser
from app.models.commercial import CommercialSummary, InvoiceOut, PurchaseOrderOut
from app.models.process import ProcessRecordOut
from app.models.project import (
    CommercialMetrics,
    DashboardResponse,
    DashboardScope,
    DocumentMetrics,
    MilestoneMetrics,
    ProcessMetrics,
    ProjectCountMetrics,
    ProjectHealth,
    ProjectOut,
    ProjectStatus,
    RaidMetrics,
    TaskMetrics,
    UpdateMetrics,
)
from app.models.task_raid import MilestoneOut, RaidOut, TaskOut
from app.services import (
    commercial_service,
    document_service,
    extraction_service,
    milestone_service,
    process_service,
    project_service,
    raid_service,
    task_service,
)
from app.services.commercial_logic import compute_commercial_summary
from app.services.date_logic import (
    is_raid_critical_open,
    is_task_open,
    is_task_overdue,
)
from app.services.process_service import count_open_high_impact


def compute_project_metrics(projects: list[ProjectOut]) -> ProjectCountMetrics:
    by_status = {status.value: 0 for status in ProjectStatus}
    by_health = {health.value: 0 for health in ProjectHealth}
    archived = 0
    active = 0

    for project in projects:
        by_status[project.status.value] = by_status.get(project.status.value, 0) + 1
        by_health[project.health.value] = by_health.get(project.health.value, 0) + 1
        if project.archived_at is not None:
            archived += 1
        if project.status == ProjectStatus.ACTIVE and project.archived_at is None:
            active += 1

    return ProjectCountMetrics(
        total=len(projects),
        active=active,
        archived=archived,
        by_status=by_status,
        by_health=by_health,
    )


def compute_last_updated(
    projects: list[ProjectOut],
    tasks: list[TaskOut],
    raid_items: list[RaidOut],
    milestones: list[MilestoneOut],
    process_records: list[ProcessRecordOut],
    purchase_orders: list[PurchaseOrderOut] | None = None,
    invoices: list[InvoiceOut] | None = None,
) -> datetime | None:
    timestamps = [p.updated_at for p in projects if p.updated_at is not None]
    timestamps.extend(t.updated_at for t in tasks if t.updated_at is not None)
    timestamps.extend(r.updated_at for r in raid_items if r.updated_at is not None)
    timestamps.extend(m.updated_at for m in milestones if m.updated_at is not None)
    timestamps.extend(
        record.updated_at for record in process_records if record.updated_at is not None
    )
    if purchase_orders:
        timestamps.extend(
            po.updated_at for po in purchase_orders if po.updated_at is not None
        )
    if invoices:
        timestamps.extend(
            inv.updated_at for inv in invoices if inv.updated_at is not None
        )
    if not timestamps:
        return None
    return max(timestamps)


def compute_task_metrics(tasks: list[TaskOut]) -> TaskMetrics:
    open_count = sum(1 for task in tasks if is_task_open(task))
    overdue_count = sum(1 for task in tasks if is_task_overdue(task))
    return TaskMetrics(
        available=True,
        message="Calculated from task records",
        open=open_count,
        overdue=overdue_count,
    )


def compute_raid_metrics(raid_items: list[RaidOut]) -> RaidMetrics:
    critical_open = sum(1 for item in raid_items if is_raid_critical_open(item))
    return RaidMetrics(
        available=True,
        message="Critical open risks and issues from RAID records",
        critical_open=critical_open,
    )


def compute_milestone_metrics(
    milestones: list[MilestoneOut],
) -> MilestoneMetrics:
    upcoming = [
        {
            "id": str(item.id),
            "project_id": str(item.project_id),
            "title": item.title,
            "due_date": item.due_date.isoformat() if item.due_date else None,
            "status": item.status.value,
        }
        for item in milestones[:5]
    ]
    return MilestoneMetrics(
        available=True,
        message="Upcoming milestones from milestone records",
        upcoming=upcoming,
    )


def compute_process_metrics(
    process_records: list[ProcessRecordOut],
) -> ProcessMetrics:
    return ProcessMetrics(
        available=True,
        message="Open high-impact process items from process records",
        open_high_impact=count_open_high_impact(process_records),
    )


def _money(value: Decimal) -> str:
    return format(value, "f")


def compute_commercial_metrics(
    summary: CommercialSummary | None = None,
) -> CommercialMetrics:
    if summary is None:
        return CommercialMetrics(
            available=True,
            message="No commercial records in scope",
            pending_items=0,
            overdue_items=0,
            by_currency=[],
            ageing=[],
        )
    by_currency = [
        {
            "currency": row.currency,
            "po_value": _money(row.po_value),
            "invoiced_amount": _money(row.invoiced_amount),
            "amount_paid": _money(row.amount_paid),
            "outstanding_amount": _money(row.outstanding_amount),
            "po_balance": _money(row.po_balance),
            "utilisation_pct": row.utilisation_pct,
        }
        for row in summary.by_currency
    ]
    ageing = [
        {
            "bucket": bucket.bucket,
            "count": bucket.count,
            "outstanding_by_currency": {
                currency: _money(amount)
                for currency, amount in bucket.outstanding_by_currency.items()
            },
        }
        for bucket in summary.ageing
    ]
    return CommercialMetrics(
        available=True,
        message="Commercial totals grouped by currency (never mixed)",
        pending_items=summary.pending_invoices,
        overdue_items=summary.overdue_invoices,
        by_currency=by_currency,
        ageing=ageing,
    )


def compute_document_metrics(
    *,
    recent: list[dict[str, object]] | None = None,
    processing_alerts: int = 0,
    pending_reviews: int = 0,
) -> DocumentMetrics:
    return DocumentMetrics(
        available=True,
        message="Upload status and extraction review from Data Upload Centre",
        recent=recent or [],
        processing_alerts=processing_alerts,
        pending_reviews=pending_reviews,
    )


def build_dashboard(
    projects: list[ProjectOut],
    tasks: list[TaskOut],
    raid_items: list[RaidOut],
    milestones: list[MilestoneOut],
    process_records: list[ProcessRecordOut] | None = None,
    purchase_orders: list[PurchaseOrderOut] | None = None,
    invoices: list[InvoiceOut] | None = None,
    commercial_summary: CommercialSummary | None = None,
    document_metrics: DocumentMetrics | None = None,
    *,
    project_id: UUID | None = None,
    include_archived: bool = False,
) -> DashboardResponse:
    records = process_records or []
    pos = purchase_orders or []
    invs = invoices or []
    return DashboardResponse(
        scope=DashboardScope(
            project_id=project_id,
            include_archived=include_archived,
        ),
        projects=compute_project_metrics(projects),
        project_summaries=projects,
        tasks=compute_task_metrics(tasks),
        raid=compute_raid_metrics(raid_items),
        milestones=compute_milestone_metrics(milestones),
        process=compute_process_metrics(records),
        updates=UpdateMetrics(
            available=False,
            message="Recent approved updates appear when updates are available.",
        ),
        commercial=compute_commercial_metrics(commercial_summary),
        documents=document_metrics
        or DocumentMetrics(
            available=True,
            message="No documents in scope",
            recent=[],
            processing_alerts=0,
            pending_reviews=0,
        ),
        last_updated_at=compute_last_updated(
            projects,
            tasks,
            raid_items,
            milestones,
            records,
            pos,
            invs,
        ),
    )


def get_dashboard(
    user: AuthenticatedUser,
    *,
    project_id: UUID | None = None,
    include_archived: bool = False,
) -> DashboardResponse:
    if project_id is not None:
        project = project_service.assert_project_owned(user, project_id)
        projects = [project]
        if not include_archived and project.archived_at is not None:
            projects = []
    else:
        projects = project_service.list_projects(
            user,
            include_archived=include_archived,
        )

    scoped_project_id = project_id
    if projects:
        tasks = task_service.list_tasks(user, project_id=scoped_project_id)
        raid_items = raid_service.list_raid_items(
            user,
            project_id=scoped_project_id,
        )
        milestones = milestone_service.list_milestones(
            user,
            project_id=scoped_project_id,
            upcoming_only=True,
            limit=5,
        )
        process_records = process_service.list_process_records(
            user,
            project_id=scoped_project_id,
        )
        purchase_orders = commercial_service.list_purchase_orders(
            user,
            project_id=scoped_project_id,
        )
        invoices = commercial_service.list_invoices(
            user,
            project_id=scoped_project_id,
            include_history=False,
        )
        recent_docs = document_service.recent_documents(
            user,
            project_id=scoped_project_id,
            limit=5,
        )
        processing_alerts = document_service.count_processing_alerts(
            user,
            project_id=scoped_project_id,
        )
        pending_reviews = len(
            extraction_service.list_candidates(
                user,
                project_id=scoped_project_id,
                status="pending",
            ),
        )
        if scoped_project_id is None:
            allowed = {project.id for project in projects}
            tasks = [task for task in tasks if task.project_id in allowed]
            raid_items = [item for item in raid_items if item.project_id in allowed]
            milestones = [
                item for item in milestones if item.project_id in allowed
            ]
            process_records = [
                item for item in process_records if item.project_id in allowed
            ]
            purchase_orders = [
                item for item in purchase_orders if item.project_id in allowed
            ]
            invoices = [item for item in invoices if item.project_id in allowed]
            recent_docs = [
                item
                for item in recent_docs
                if UUID(str(item["project_id"])) in allowed
            ]
        commercial_summary = compute_commercial_summary(purchase_orders, invoices)
        document_metrics = compute_document_metrics(
            recent=recent_docs,
            processing_alerts=processing_alerts,
            pending_reviews=pending_reviews,
        )
    else:
        tasks = []
        raid_items = []
        milestones = []
        process_records = []
        purchase_orders = []
        invoices = []
        commercial_summary = None
        document_metrics = compute_document_metrics()

    return build_dashboard(
        projects,
        tasks,
        raid_items,
        milestones,
        process_records,
        purchase_orders,
        invoices,
        commercial_summary,
        document_metrics,
        project_id=project_id,
        include_archived=include_archived,
    )
