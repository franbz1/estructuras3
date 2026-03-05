import pytest

from transaction_engine.registry import (
    UnknownTransactionTypeError,
    create_default_registry,
)


def test_registry_raises_for_unknown_transaction_type() -> None:
    registry = create_default_registry()

    with pytest.raises(UnknownTransactionTypeError):
        registry.build_steps("unknown_type")


def test_registry_returns_expected_order_for_type_1() -> None:
    registry = create_default_registry()
    step_queue = registry.build_steps("transaction_type_1")

    step_names = []
    while not step_queue.is_empty():
        step_names.append(step_queue.dequeue().name)

    assert step_names == ["debit", "validate", "credit"]
