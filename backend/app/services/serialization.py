from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID


def now_iso() -> str:
    return datetime.now(UTC).isoformat()


def serialize_payload(data: dict[str, Any]) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    for key, value in data.items():
        if value is None:
            payload[key] = None
        elif isinstance(value, Decimal):
            payload[key] = str(value)
        elif isinstance(value, UUID):
            payload[key] = str(value)
        elif hasattr(value, "value"):
            payload[key] = value.value
        elif hasattr(value, "isoformat"):
            payload[key] = value.isoformat()
        else:
            payload[key] = value
    return payload
