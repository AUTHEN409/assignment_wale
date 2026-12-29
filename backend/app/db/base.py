"""SQLAlchemy declarative base for future Phase 2+ ORM models."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all database ORM models.

    Business tables are intentionally NOT defined in Phase 1.
    """
