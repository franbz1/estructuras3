from __future__ import annotations

from abc import ABC, abstractmethod

from transaction_engine.models import StepExecutionResult, TransactionContext


class BaseTransactionStep(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def execute(self, context: TransactionContext) -> StepExecutionResult:
        raise NotImplementedError

    @abstractmethod
    def rollback(self, context: TransactionContext) -> None:
        raise NotImplementedError


class DebitStep(BaseTransactionStep):
    @property
    def name(self) -> str:
        return "debit"

    def execute(self, context: TransactionContext) -> StepExecutionResult:
        source_balance = context.get("source_balance", 0)
        amount = context.get("amount", 0)

        if source_balance < amount:
            return StepExecutionResult(success=False, error_message="Insufficient source balance")

        context.set("source_balance", source_balance - amount)
        _append_trace(context, "execution_trace", self.name)
        return StepExecutionResult(success=True)

    def rollback(self, context: TransactionContext) -> None:
        source_balance = context.get("source_balance", 0)
        amount = context.get("amount", 0)
        context.set("source_balance", source_balance + amount)
        _append_trace(context, "rollback_trace", self.name)


class ValidateStep(BaseTransactionStep):
    @property
    def name(self) -> str:
        return "validate"

    def execute(self, context: TransactionContext) -> StepExecutionResult:
        _append_trace(context, "execution_trace", self.name)
        is_valid = context.get("is_valid", True)
        if not is_valid:
            return StepExecutionResult(success=False, error_message="Validation rejected transaction")
        return StepExecutionResult(success=True)

    def rollback(self, context: TransactionContext) -> None:
        _append_trace(context, "rollback_trace", self.name)


class CreditStep(BaseTransactionStep):
    @property
    def name(self) -> str:
        return "credit"

    def execute(self, context: TransactionContext) -> StepExecutionResult:
        destination_balance = context.get("destination_balance", 0)
        amount = context.get("amount", 0)
        context.set("destination_balance", destination_balance + amount)
        _append_trace(context, "execution_trace", self.name)
        return StepExecutionResult(success=True)

    def rollback(self, context: TransactionContext) -> None:
        destination_balance = context.get("destination_balance", 0)
        amount = context.get("amount", 0)
        context.set("destination_balance", destination_balance - amount)
        _append_trace(context, "rollback_trace", self.name)


def _append_trace(context: TransactionContext, trace_key: str, value: str) -> None:
    trace = context.get(trace_key)
    if trace is None:
        trace = []
        context.set(trace_key, trace)
    trace.append(value)
