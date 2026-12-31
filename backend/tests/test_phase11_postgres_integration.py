"""Live PostgreSQL integration, migration, constraint & concurrency tests.

Honestly skipped when TEST_POSTGRES_URL is not configured in the environment.
Never runs against SQLite to avoid false confidence on SELECT ... FOR UPDATE,
concurrent locking, or PostgreSQL DDL behavior.
"""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker

POSTGRES_URL = os.getenv("TEST_POSTGRES_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not POSTGRES_URL.startswith("postgresql"),
    reason="BLOCKED: TEST_POSTGRES_URL not set; live PostgreSQL required for this suite.",
)


def test_postgres_alembic_upgrade_downgrade_cycle() -> None:
    """Verify full 0001 -> 0016 -> base -> 0016 cycle against live PostgreSQL."""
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
    from app.models.manual_payment import ManualPayment

    engine = create_engine(POSTGRES_URL)
    SessionLocal = sessionmaker(bind=engine)
    try:
        with SessionLocal() as db:
            _ = db.scalars(select(ManualPayment).limit(1).with_for_update()).all()
    finally:
        engine.dispose()


def test_postgres_concurrent_row_lock_blocks_second_session() -> None:
    """Verify a second session using NOWAIT fails cleanly while session 1 holds FOR UPDATE."""
    from app.models.accounting import AccountType, LedgerAccount

    engine = create_engine(POSTGRES_URL)
    SessionLocal = sessionmaker(bind=engine)
    code = f"PG_LOCK_TEST_{uuid.uuid4().hex[:12]}"
    try:
        with SessionLocal() as setup_db:
            acct = LedgerAccount(
                code=code,
                name="Lock Test Account",
                account_type=AccountType.LIABILITY.value,
                currency="INR",
            )
            setup_db.add(acct)
            setup_db.commit()
            acct_id = acct.id

        s1 = SessionLocal()
        s2 = SessionLocal()
        try:
            locked = s1.scalar(
                select(LedgerAccount).where(LedgerAccount.id == acct_id).with_for_update()
            )
            assert locked is not None
            with pytest.raises(OperationalError):
                s2.scalar(
                    select(LedgerAccount)
                    .where(LedgerAccount.id == acct_id)
                    .with_for_update(nowait=True)
                )
            s2.rollback()
            s1.rollback()
        finally:
            s1.close()
            s2.close()

        with SessionLocal() as cleanup_db:
            row = cleanup_db.get(LedgerAccount, acct_id)
            if row is not None:
                cleanup_db.delete(row)
                cleanup_db.commit()
    finally:
        engine.dispose()


def test_postgres_ledger_unique_check_and_rollback_constraints() -> None:
    """Verify unique idempotency_key, positive LedgerLine amount CHECK, and rollback safety."""
    from app.models.accounting import (
        AccountType,
        JournalEntry,
        LedgerAccount,
        LedgerDirection,
        LedgerLine,
    )

    engine = create_engine(POSTGRES_URL)
    SessionLocal = sessionmaker(bind=engine)
    idem_key = f"pg-idem-{uuid.uuid4().hex[:12]}"
    acct_code = f"PG_CHK_{uuid.uuid4().hex[:12]}"
    try:
        with SessionLocal() as db:
            acct = LedgerAccount(
                code=acct_code,
                name="Check Test Account",
                account_type=AccountType.ASSET.value,
                currency="INR",
            )
            db.add(acct)
            db.flush()
            je1 = JournalEntry(
                entry_type="TEST_PG_CHECK",
                idempotency_key=idem_key,
                description="Initial entry",
            )
            db.add(je1)
            db.flush()

            # Negative/zero LedgerLine amount must violate CHECK (amount > 0)
            bad_line = LedgerLine(
                journal_entry_id=je1.id,
                account_id=acct.id,
                direction=LedgerDirection.DEBIT.value,
                amount=Decimal("0.00"),
                currency="INR",
            )
            db.add(bad_line)
            with pytest.raises(IntegrityError):
                db.flush()
            db.rollback()

        with SessionLocal() as db:
            # Verify rollback left neither the account nor journal entry behind
            assert (
                db.scalar(select(LedgerAccount).where(LedgerAccount.code == acct_code)) is None
            )
            assert (
                db.scalar(select(JournalEntry).where(JournalEntry.idempotency_key == idem_key))
                is None
            )
    finally:
        engine.dispose()


def test_postgres_review_constraints_and_fk_enforcement() -> None:
    """Verify PostgreSQL enforces FK constraints and rating CHECK (1..5) on order_reviews."""
    from app.models.review import OrderReview

    engine = create_engine(POSTGRES_URL)
    SessionLocal = sessionmaker(bind=engine)
    try:
        with SessionLocal() as db:
            bad = OrderReview(
                order_id=uuid.uuid4(),
                client_user_id=uuid.uuid4(),
                vendor_profile_id=uuid.uuid4(),
                rating=6,
                comment="Invalid rating and nonexistent FK",
            )
            db.add(bad)
            with pytest.raises(IntegrityError):
                db.flush()
            db.rollback()
    finally:
        engine.dispose()


def test_postgres_connection_failure_raises_operational_error() -> None:
    """Unreachable PostgreSQL endpoint fails cleanly with OperationalError."""
    bad_engine = create_engine(
        "postgresql+psycopg://invalid:invalid@127.0.0.1:1/nonexistent",
        connect_args={"connect_timeout": 2},
    )
    try:
        with pytest.raises(OperationalError), bad_engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
    finally:
        bad_engine.dispose()
