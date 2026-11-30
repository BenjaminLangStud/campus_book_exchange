"""In-memory storage for student accounts."""

from campus_book_exchange.models import Student


class InMemoryStudentRepository:
    """Store student accounts in process memory."""

    def __init__(self) -> None:
        self._students_by_id: dict[str, Student] = {}
        self._student_ids_by_username: dict[str, str] = {}

    def add(self, student: Student) -> None:
        """Add a student account, rejecting duplicate IDs or usernames."""
        username_key = student.username.casefold()
        if student.student_id in self._students_by_id:
            raise ValueError("A student with this identifier already exists.")
        if username_key in self._student_ids_by_username:
            raise ValueError("A student with this username already exists.")

        self._students_by_id[student.student_id] = student
        self._student_ids_by_username[username_key] = student.student_id

    def get_by_id(self, student_id: str) -> Student | None:
        """Return a student by identifier, if present."""
        return self._students_by_id.get(student_id)

    def get_by_username(self, username: str) -> Student | None:
        """Return a student by case-insensitive username, if present."""
        student_id = self._student_ids_by_username.get(username.casefold())
        if student_id is None:
            return None
        return self._students_by_id[student_id]
