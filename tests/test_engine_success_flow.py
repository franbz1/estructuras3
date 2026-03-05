import asyncio
import time

from transaction_engine.engine import TransactionEngine
from transaction_engine.models import TransactionStatus
from transaction_engine.registry import create_default_registry


def test_engine_commits_transaction_type_1_when_all_steps_succeed() -> None:
    engine = TransactionEngine(registry=create_default_registry())
    transaction_id = engine.submit(
        transaction_type="transaction_type_1",
        context_data={
            "amount": 30,
            "source_balance": 100,
            "destination_balance": 20,
            "is_valid": True,
        },
    )
    pending_transactions = engine.get_pending_transactions()
    assert len(pending_transactions) == 1
    assert pending_transactions[0].transaction_id == transaction_id

    transaction = engine.process_next()

    assert transaction is not None
    assert transaction.transaction_id == transaction_id
    assert transaction.status is TransactionStatus.COMMITTED
    assert transaction.context.get("source_balance") == 70
    assert transaction.context.get("destination_balance") == 50
    assert transaction.context.get("execution_trace") == ["debit", "validate", "credit"]
    assert engine.get_failed_transactions() == []


def test_engine_process_next_async_respects_transaction_latency() -> None:
    engine = TransactionEngine(registry=create_default_registry())
    engine.submit(
        transaction_type="transaction_type_1",
        context_data={
            "amount": 10,
            "source_balance": 100,
            "destination_balance": 0,
            "is_valid": True,
        },
        latency_seconds=0.03,
    )

    start_time = time.perf_counter()
    transaction = asyncio.run(engine.process_next_async())
    elapsed = time.perf_counter() - start_time

    assert transaction is not None
    assert transaction.status is TransactionStatus.COMMITTED
    assert transaction.latency_seconds == 0.03
    assert elapsed >= 0.02
