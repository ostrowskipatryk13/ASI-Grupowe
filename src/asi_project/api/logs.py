"""Logi JSON usługi: jedna linia JSON na zdarzenie"""

import json
from datetime import UTC, datetime
from typing import Any


def log_event(event: str, severity: str = "INFO", **fields: Any) -> dict[str, Any]:
    """Wypisuje na stdout jedną linię JSON. Nie przekazuj tu sekretów (API_KEY)."""
    record = {
        "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds"),
        "severity": severity,
        "event": event,
        **fields,
    }
    print(json.dumps(record, ensure_ascii=False), flush=True)
    return record
