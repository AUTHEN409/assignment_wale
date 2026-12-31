"""Live AWS S3 & ClamAV integration tests for Phase 15 Task 3.

Honestly skipped when TEST_S3_BUCKET / TEST_CLAMAV_HOST are not configured.
Never substitutes mocked clients for real AWS S3 or clamd validation.
"""

from __future__ import annotations

import os
import uuid

import pytest

from app.services.malware_scanner import ClamAVSocketScanner
from app.services.storage import S3StorageBackend

TEST_S3_BUCKET = os.getenv("TEST_S3_BUCKET", "").strip()
TEST_AWS_REGION = os.getenv("TEST_AWS_REGION", "ap-south-1").strip()
TEST_CLAMAV_HOST = os.getenv("TEST_CLAMAV_HOST", "").strip()
TEST_CLAMAV_PORT = int(os.getenv("TEST_CLAMAV_PORT", "3310"))


@pytest.mark.skipif(
    not TEST_S3_BUCKET,
    reason="BLOCKED: TEST_S3_BUCKET not set; live isolated S3 bucket required.",
)
def test_s3_live_private_roundtrip_and_cleanup() -> None:
    s3 = S3StorageBackend(bucket=TEST_S3_BUCKET, region=TEST_AWS_REGION)
    key = f"phase15-tests/{uuid.uuid4().hex}.txt"
    payload = b"assignment-wale-s3-smoke-test"
    try:
        s3.save(key, payload)
        assert s3.read(key) == payload
        url = s3.generate_presigned_download_url(key, filename="smoke.txt", expires_in=60)
        assert url.startswith("https://")
    finally:
        s3.delete(key)


@pytest.mark.skipif(
    not TEST_CLAMAV_HOST,
    reason="BLOCKED: TEST_CLAMAV_HOST not set; live clamd required.",
)
def test_clamav_live_clean_and_eicar_signature() -> None:
    from app.models.chat import FileScanStatus

    scanner = ClamAVSocketScanner(
        host=TEST_CLAMAV_HOST, port=TEST_CLAMAV_PORT, timeout_seconds=10.0
    )
    clean_res = scanner.scan(b"Assignment Wale clean text fixture.")
    assert clean_res.status == FileScanStatus.CLEAN

    # Harmless industry-standard EICAR anti-virus test string (NOT real malware)
    eicar = (
        b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    )
    inf_res = scanner.scan(eicar)
    assert inf_res.status == FileScanStatus.INFECTED
