"""Helpers shared by unit and integration tests."""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class MutableClock:
    """A controllable timezone-aware clock for lifecycle tests."""

    current_time: datetime

    def __call__(self) -> datetime:
        return self.current_time
