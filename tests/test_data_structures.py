import pytest

from transaction_engine.data_structures import CustomQueue, CustomStack, FixedSizeFailureArray


def test_custom_queue_behaves_as_fifo() -> None:
    queue = CustomQueue[int]()
    queue.enqueue(10)
    queue.enqueue(20)
    queue.enqueue(30)

    assert queue.size() == 3
    assert queue.peek() == 10
    assert queue.dequeue() == 10
    assert queue.dequeue() == 20
    assert queue.dequeue() == 30
    assert queue.is_empty() is True


def test_custom_queue_raises_when_dequeue_from_empty() -> None:
    queue = CustomQueue[int]()

    with pytest.raises(IndexError):
        queue.dequeue()


def test_custom_queue_to_list_returns_pending_items_in_order() -> None:
    queue = CustomQueue[int]()
    queue.enqueue(1)
    queue.enqueue(2)
    queue.enqueue(3)
    queue.dequeue()

    assert queue.to_list() == [2, 3]


def test_custom_stack_behaves_as_lifo() -> None:
    stack = CustomStack[str]()
    stack.push("first")
    stack.push("second")

    assert stack.peek() == "second"
    assert stack.pop() == "second"
    assert stack.pop() == "first"
    assert stack.is_empty() is True


def test_custom_stack_raises_when_pop_from_empty() -> None:
    stack = CustomStack[int]()

    with pytest.raises(IndexError):
        stack.pop()


def test_fixed_size_failure_array_overwrites_oldest_items() -> None:
    records = FixedSizeFailureArray[int](capacity=3)
    records.append(1)
    records.append(2)
    records.append(3)
    records.append(4)
    records.append(5)

    assert records.count() == 3
    assert records.get_all_latest() == [3, 4, 5]
