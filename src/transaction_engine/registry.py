from __future__ import annotations

from typing import Callable, Iterable

from transaction_engine.data_structures import CustomQueue
from transaction_engine.steps import BaseTransactionStep, CreditStep, DebitStep, ValidateStep


class UnknownTransactionTypeError(ValueError):
    pass


class TransactionTypeRegistry:
    def __init__(self) -> None:
        self._factories: dict[str, Callable[[], Iterable[BaseTransactionStep]]] = {}

    def register(self, transaction_type: str, factory: Callable[[], Iterable[BaseTransactionStep]]) -> None:
        self._factories[transaction_type] = factory

    def build_steps(self, transaction_type: str) -> CustomQueue[BaseTransactionStep]:
        if transaction_type not in self._factories:
            raise UnknownTransactionTypeError(f"Transaction type '{transaction_type}' is not registered")

        step_queue: CustomQueue[BaseTransactionStep] = CustomQueue()
        for step in self._factories[transaction_type]():
            step_queue.enqueue(step)
        return step_queue


def build_transaction_type_1_steps() -> list[BaseTransactionStep]:
    return [DebitStep(), ValidateStep(), CreditStep()]


def create_default_registry() -> TransactionTypeRegistry:
    registry = TransactionTypeRegistry()
    registry.register("transaction_type_1", build_transaction_type_1_steps)
    return registry
