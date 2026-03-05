from transaction_engine.constants import FAILED_TRANSACTIONS_CAPACITY
from transaction_engine.engine import TransactionEngine
from transaction_engine.models import StepExecutionResult, TransactionContext
from transaction_engine.registry import TransactionTypeRegistry
from transaction_engine.steps import BaseTransactionStep


class AlwaysFailStep(BaseTransactionStep):
    @property
    def name(self) -> str:
        return "always_fail"

    def execute(self, context: TransactionContext) -> StepExecutionResult:
        return StepExecutionResult(success=False, error_message="Intentional failure")

    def rollback(self, context: TransactionContext) -> None:
        return None


def test_failed_transactions_buffer_keeps_last_capacity_items() -> None:
    registry = TransactionTypeRegistry()
    registry.register("always_fail_type", lambda: [AlwaysFailStep()])
    engine = TransactionEngine(registry=registry, failed_transactions_capacity=FAILED_TRANSACTIONS_CAPACITY)

    submitted_ids = []
    total_failures = FAILED_TRANSACTIONS_CAPACITY + 5

    for _ in range(total_failures):
        submitted_ids.append(engine.submit("always_fail_type", {}))

    engine.process_all()

    failed_records = engine.get_failed_transactions()
    assert len(failed_records) == FAILED_TRANSACTIONS_CAPACITY
    assert [record.transaction_id for record in failed_records] == submitted_ids[-FAILED_TRANSACTIONS_CAPACITY:]
