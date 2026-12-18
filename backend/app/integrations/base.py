from dataclasses import dataclass
from typing import Any


@dataclass
class AdapterDispatchResult:
    dispatched: bool
    status: str
    external_id: str | None = None
    reason: str | None = None
    metadata: dict[str, Any] | None = None
