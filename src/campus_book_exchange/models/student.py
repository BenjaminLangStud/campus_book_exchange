"""Student account domain model."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class Student:
    """A student account with a one-way password hash."""

    student_id: str
    username: str
    password_hash: str = field(repr=False)
