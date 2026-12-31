"""Phase 11 live PostgreSQL integration & concurrency tests.

Honestly skipped when TEST_POSTGRES_URL is not configured in the environment.
Never runs against SQLite to avoid false confidence on SELECT ... FOR UPDATE.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not POSTGRES_URL.startswith("postgresql"),
    reason="BLOCKED: TEST_POSTGRES_URL not set; live PostgreSQL required for this suite.",
)


def test_postgres_alembic_upgrade_downgrade_cycle() -> None:
    backend_dir = Path(__file__).resolve().parents[1]
    env = {**os.environ, "DATABASE_URL": POSTGRES_URL}
    for args in (
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        [sys.executable, "-m", "alembic", "downgrade", "base"],
        [sys.executable, "-m", "alembic", "upgrade", "head"],
    ):
        proc = subprocess.run(  # noqa: S603
            args, cwd=backend_dir, env=env, capture_output=True, text=True
        )
        assert proc.returncode == 0, f"{args} failed:\n{proc.stdout}\n{proc.stderr}"


def test_postgres_row_locking_compiles_and_executes() -> None:
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker

    from app.models.manual_payment import ManualPayment

    engine = create_engine(POSTGRES_URL)
    SessionLocal = sessionmaker(bind=engine)
    try:
        with SessionLocal() as db:
            # Executes real PostgreSQL FOR UPDATE planner path without error.
            _ = db.scalars(select(ManualPayment).limit(1).with_for_update()).all()
    finally:
        engine.dispose()
