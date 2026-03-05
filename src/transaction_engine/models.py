from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from transaction_engine.data_structures import CustomQueue


class TransactionStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMMITTED = "committed"
    ROLLING_BACK = "rolling_back"
    ROLLED_BACK = "rolled_back"
    FAILED = "failed"


@dataclass(slots=True)
class StepExecutionResult:
    success: bool
    error_message: str | None = None


@dataclass(slots=True)
class TransactionContext:
    values: dict[str, Any] = field(default_factory=dict)

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.values[key] = value


@dataclass(slots=True)
class FailureRecord:
    transaction_id: UUID
    transaction_type: str
    failed_step_name: str
    error_message: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    rollback_executed: bool = True


@dataclass(slots=True)
class Transaction:
    transaction_type: str
    step_queue: CustomQueue[Any]
    context: TransactionContext
    latency_seconds: float = 0.0
    transaction_id: UUID = field(default_factory=uuid4)
    status: TransactionStatus = TransactionStatus.PENDING
