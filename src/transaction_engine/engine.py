from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from typing import Any
from uuid import UUID

from transaction_engine.constants import FAILED_TRANSACTIONS_CAPACITY
from transaction_engine.data_structures import CustomQueue, CustomStack, FixedSizeFailureArray
from transaction_engine.models import FailureRecord, Transaction, TransactionContext, TransactionStatus
from transaction_engine.registry import TransactionTypeRegistry
from transaction_engine.steps import BaseTransactionStep


class TransactionEngine:
    def __init__(
        self,
        registry: TransactionTypeRegistry,
        failed_transactions_capacity: int = FAILED_TRANSACTIONS_CAPACITY,
    ) -> None:
        self._registry = registry
        self._transaction_queue: CustomQueue[Transaction] = CustomQueue()
        self._failed_transactions = FixedSizeFailureArray[FailureRecord](failed_transactions_capacity)

    def submit(self, transaction_type: str, context_data: dict[str, Any], latency_seconds: float = 0.0) -> UUID:
        normalized_latency = max(0.0, latency_seconds)
        step_queue = self._registry.build_steps(transaction_type)
        transaction = Transaction(
            transaction_type=transaction_type,
            step_queue=step_queue,
            context=TransactionContext(dict(context_data)),
            latency_seconds=normalized_latency,
        )
        self._transaction_queue.enqueue(transaction)
        return transaction.transaction_id

    def process_next(self) -> Transaction | None:
        return asyncio.run(self.process_next_async())

    async def process_next_async(
        self,
        on_transaction_started: Callable[[Transaction], None] | None = None,
    ) -> Transaction | None:
        if self._transaction_queue.is_empty():
            return None

        transaction = self._transaction_queue.dequeue()
        return await self._process_transaction_async(
            transaction=transaction,
            on_transaction_started=on_transaction_started,
        )

    def process_all(self) -> list[Transaction]:
        return asyncio.run(self.process_all_async())

    async def process_all_async(self) -> list[Transaction]:
        queued_transactions: list[Transaction] = []
        while not self._transaction_queue.is_empty():
            queued_transactions.append(self._transaction_queue.dequeue())

        if not queued_transactions:
            return []

        return await asyncio.gather(*(self._process_transaction_async(transaction) for transaction in queued_transactions))

    async def _process_transaction_async(
        self,
        transaction: Transaction,
        on_transaction_started: Callable[[Transaction], None] | None = None,
    ) -> Transaction:
        transaction.status = TransactionStatus.RUNNING
        if on_transaction_started is not None:
            on_transaction_started(transaction)
        if transaction.latency_seconds > 0:
            await asyncio.sleep(transaction.latency_seconds)
        rollback_stack: CustomStack[BaseTransactionStep] = CustomStack()

        while not transaction.step_queue.is_empty():
            step = transaction.step_queue.dequeue()
            result = step.execute(transaction.context)
            if inspect.isawaitable(result):
                result = await result

            if result.success:
                rollback_stack.push(step)
                continue

            transaction.status = TransactionStatus.ROLLING_BACK
            await self._run_rollback_async(rollback_stack, transaction.context)
            transaction.status = TransactionStatus.ROLLED_BACK
            self._failed_transactions.append(
                FailureRecord(
                    transaction_id=transaction.transaction_id,
                    transaction_type=transaction.transaction_type,
                    failed_step_name=step.name,
                    error_message=result.error_message or "Unknown transaction failure",
                    rollback_executed=True,
                )
            )
            return transaction

        transaction.status = TransactionStatus.COMMITTED
        return transaction

    def get_failed_transactions(self) -> list[FailureRecord]:
        return self._failed_transactions.get_all_latest()

    def get_pending_transactions_count(self) -> int:
        return self._transaction_queue.size()

    def get_pending_transactions(self) -> list[Transaction]:
        return self._transaction_queue.to_list()

    async def _run_rollback_async(
        self,
        rollback_stack: CustomStack[BaseTransactionStep],
        context: TransactionContext,
    ) -> None:
        while not rollback_stack.is_empty():
            step_to_revert = rollback_stack.pop()
            rollback_result = step_to_revert.rollback(context)
            if inspect.isawaitable(rollback_result):
                await rollback_result
