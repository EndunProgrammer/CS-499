# --- DATA STRUCTURES ---
# The data_structures.py file contains data models for optimizing data management.
# It handles data inversion, ordering, and enhances space complexity.

from collections import deque
from dataclasses import dataclass
from typing import List, Optional, Iterator, Deque


# An immutable (cannot be modified after instance creation) value object
# used to represent a single parsed track (song).
@dataclass(frozen=True)
class TrackRecord:
    title: str
    artist: str

    # Return a cleaned, lowercase key containing the title and artist to be used for indexing.
    @property
    def normalized_key(self) -> str:
        return f"{self.title.strip().lower()}::{self.artist.strip().lower()}"


# Last-In, First-Out (LIFO) Stack List Data Structure
# Used to invert the newest to oldest tracks chronology into the older to newest order.
class TrackStack:

    # Initialize a list of TrackRecord objects.
    def __init__(self) -> None:
        self.items: List[TrackRecord] = []

    # Pushes a TrackRecord object onto the top of the TrackStack list.
    def push(self, track: TrackRecord) -> None:
        self.items.append(track)

    # Removes and returns the topmost TrackRecord object in the TrackStack list.
    def pop(self) -> TrackRecord:
        if self.is_empty():
            raise IndexError("Unable to pop from an empty TrackStack.")
        return self.items.pop()

    # Returns the topmost TrackRecord object in the TrackStack list.
    # Will return None if the TrackStack list is empty.
    def peek(self) -> Optional[TrackRecord]:
        if not self.is_empty():
            return self.items[-1]
        else:
            return None

    # Returns True if the TrackStack list is empty.
    def is_empty(self) -> bool:
        return len(self.items) == 0

    # Returns an integer value for the amount of objects in the TrackStack list.
    def size(self) -> int:
        return len(self.items)

    # Yields all objects in the TrackStack list until empty.
    # This produces the inverted order by using the yield keyword instead of return.
    # The yield keyword sends a continuous stream of individual values.
    def drain(self) -> Iterator[TrackRecord]:
        while not self.is_empty():
            yield self.pop()


# Explicit First-In, First-Out (FIFO) Queue using collections.deque
# to preserve top-to-bottom playlist ordering.
class TrackQueue:

    def __init__(self) -> None:
        self.items: Deque[TrackRecord] = deque()

    def enqueue(self, track: TrackRecord) -> None:
        self.items.append(track)

    def dequeue(self) -> TrackRecord:
        if self.is_empty():
            raise IndexError("Cannot dequeue from an empty TrackQueue.")
        return self.items.popleft()

    def peek(self) -> Optional[TrackRecord]:
        if not self.is_empty():
            return self.items[0]
        return None

    def is_empty(self) -> bool:
        return len(self.items) == 0

    def size(self) -> int:
        return len(self.items)

    # Yields all items by dequeuing from front until empty
    # while preserving the input order.
    def drain(self) -> Iterator[TrackRecord]:
        while not self.is_empty():
            yield self.dequeue()
