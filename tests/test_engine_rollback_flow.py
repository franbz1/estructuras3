from transaction_engine.engine import TransactionEngine
from transaction_engine.models import StepExecutionResult, TransactionContext, TransactionStatus
from transaction_engine.registry import TransactionTypeRegistry
from transaction_engine.steps import BaseTransactionStep


class SuccessfulTrackingStep(BaseTransactionStep):
    def __init__(self, step_name: str) -> None:
        self._step_name = step_name

    @property
    def name(self) -> str:
        return self._step_name

    def execute(self, context: TransactionContext) -> StepExecutionResult:
        execution_trace = context.get("execution_trace", [])
        execution_trace.append(f"execute:{self.name}")
        context.set("execution_trace", execution_trace)
        return StepExecutionResult(success=True)

    def rollback(self, context: TransactionContext) -> None:
        rollback_trace = context.get("rollback_trace", [])
        rollback_trace.append(f"rollback:{self.name}")
        context.set("rollback_trace", rollback_trace)


class FailingTrackingStep(BaseTransactionStep):
    def __init__(self, step_name: str) -> None:
        self._step_name = step_name

    @property
    def name(self) -> str:
        return self._step_name

    def execute(self, context: TransactionContext) -> StepExecutionResult:
        execution_trace = context.get("execution_trace", [])
        execution_trace.append(f"execute:{self.name}")
        context.set("execution_trace", execution_trace)
        return StepExecutionResult(success=False, error_message="Forced failure for rollback test")

    def rollback(self, context: TransactionContext) -> None:
        rollback_trace = context.get("rollback_trace", [])
        rollback_trace.append(f"rollback:{self.name}")
        context.set("rollback_trace", rollback_trace)


def test_engine_rolls_back_executed_steps_in_reverse_order() -> None:
    registry = TransactionTypeRegistry()
    registry.register(
        "rollback_test_type",
        lambda: [
            SuccessfulTrackingStep("step_1"),
            SuccessfulTrackingStep("step_2"),
            FailingTrackingStep("step_3"),
        ],
    )
    engine = TransactionEngine(registry=registry)
    transaction_id = engine.submit(transaction_type="rollback_test_type", context_data={})

    transaction = engine.process_next()

    assert transaction is not None
    assert transaction.transaction_id == transaction_id
    assert transaction.status is TransactionStatus.ROLLED_BACK
    assert transaction.context.get("execution_trace") == [
        "execute:step_1",
        "execute:step_2",
        "execute:step_3",
    ]
    assert transaction.context.get("rollback_trace") == [
        "rollback:step_2",
        "rollback:step_1",
    ]

    failed_transactions = engine.get_failed_transactions()
    assert len(failed_transactions) == 1
    assert failed_transactions[0].failed_step_name == "step_3"
    assert failed_transactions[0].rollback_executed is True
