from app.core.errors import AppError
from app.db.supabase import check_database_connectivity, get_supabase_client


def require_supabase_client():
    status = check_database_connectivity()
    if not status["reachable"]:
        raise AppError(
            "supabase_unavailable",
            status["message"],
            status_code=503,
            details=status,
        )
    return get_supabase_client()
