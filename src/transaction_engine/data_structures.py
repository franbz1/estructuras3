from __future__ import annotations

from typing import Generic, Optional, TypeVar


T = TypeVar("T")


class CustomQueue(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []
        self._head_index = 0

    def enqueue(self, item: T) -> None:
        self._items.append(item)

    def dequeue(self) -> T:
        if self.is_empty():
            raise IndexError("Cannot dequeue from an empty queue")

        item = self._items[self._head_index]
        self._head_index += 1

        if self._head_index > 50 and self._head_index >= len(self._items) // 2:
            self._items = self._items[self._head_index :]
            self._head_index = 0

        return item

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("Cannot peek an empty queue")
        return self._items[self._head_index]

    def is_empty(self) -> bool:
        return self.size() == 0

    def size(self) -> int:
        return len(self._items) - self._head_index

    def to_list(self) -> list[T]:
        return list(self._items[self._head_index :])


class CustomStack(Generic[T]):
    def __init__(self) -> None:
        self._items: list[T] = []

    def push(self, item: T) -> None:
        self._items.append(item)

    def pop(self) -> T:
        if self.is_empty():
            raise IndexError("Cannot pop from an empty stack")
        return self._items.pop()

    def peek(self) -> T:
        if self.is_empty():
            raise IndexError("Cannot peek an empty stack")
        return self._items[-1]

    def is_empty(self) -> bool:
        return len(self._items) == 0

    def size(self) -> int:
        return len(self._items)


class FixedSizeFailureArray(Generic[T]):
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("Capacity must be greater than zero")

        self._capacity = capacity
        self._items: list[Optional[T]] = [None] * capacity
        self._next_write_index = 0
        self._count = 0

    def append(self, item: T) -> None:
        self._items[self._next_write_index] = item
        self._next_write_index = (self._next_write_index + 1) % self._capacity
        self._count = min(self._count + 1, self._capacity)

    def get_all_latest(self) -> list[T]:
        if self._count == 0:
            return []

        if self._count < self._capacity:
            return [item for item in self._items[: self._count] if item is not None]

        ordered_items: list[T] = []
        for offset in range(self._count):
            index = (self._next_write_index + offset) % self._capacity
            item = self._items[index]
            if item is not None:
                ordered_items.append(item)

        return ordered_items

    def count(self) -> int:
        return self._count
