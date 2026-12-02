"""SQLite storage for student accounts."""

import sqlite3

from campus_book_exchange.models import Student

from .sqlite_database import SQLiteDatabase


class SQLiteStudentRepository:
    """Store student accounts in SQLite."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database

    def add(self, student: Student) -> None:
        """Add a student, rejecting duplicate IDs or case-insensitive usernames."""
        try:
            with self._database.connection() as connection:
                connection.execute(
                    """
                    INSERT INTO students (student_id, username, username_key, password_hash)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        student.student_id,
                        student.username,
                        student.username.casefold(),
                        student.password_hash,
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError(
                "A student with this identifier or username already exists."
            ) from error

    def get_by_id(self, student_id: str) -> Student | None:
        """Return a student by identifier, if present."""
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT student_id, username, password_hash FROM students "
                "WHERE student_id = ?",
                (student_id,),
            ).fetchone()
        return self._student_from_row(row) if row is not None else None

    def get_by_username(self, username: str) -> Student | None:
        """Return a student by case-insensitive username, if present."""
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT student_id, username, password_hash FROM students "
                "WHERE username_key = ?",
                (username.casefold(),),
            ).fetchone()
        return self._student_from_row(row) if row is not None else None

    @staticmethod
    def _student_from_row(row: sqlite3.Row) -> Student:
        return Student(
            student_id=str(row["student_id"]),
            username=str(row["username"]),
            password_hash=str(row["password_hash"]),
        )
