"""Value conversions shared by SQLite repositories."""

from datetime import datetime, timezone


def serialize_datetime(value: datetime) -> str:
    """Serialize a timezone-aware datetime as an ISO-8601 UTC value."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("SQLite timestamps must be timezone-aware.")
    return value.astimezone(timezone.utc).isoformat()


def deserialize_datetime(value: str) -> datetime:
    """Restore an ISO-8601 timestamp as a timezone-aware UTC datetime."""
    parsed_value = datetime.fromisoformat(value)
    if parsed_value.tzinfo is None or parsed_value.utcoffset() is None:
        raise ValueError("Stored SQLite timestamps must be timezone-aware.")
    return parsed_value.astimezone(timezone.utc)
