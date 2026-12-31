"""Mocked unit tests for Phase 15 Task 3: S3 failure handling & ClamAV hardening."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.core.config import Settings
from app.models.chat import FileScanStatus
from app.services.malware_scanner import (
    ClamAVSocketScanner,
    ScanResult,
    UnconfiguredMalwareScanner,
    scan_upload_or_reject,
)
from app.services.storage import S3StorageBackend


class _FakeNoSuchKeyError(Exception):
    response = {"Error": {"Code": "NoSuchKey"}}


def test_s3_key_validation_blocks_traversal_null_and_control_chars() -> None:
    s3 = S3StorageBackend(bucket="acadly-private", client=MagicMock())
    for bad_key in ("../secret", "a/../../b", "dir\\file.pdf", "a\x00b.pdf", "bad\nkey.pdf"):
        with pytest.raises(HTTPException) as exc:
            s3.save(bad_key, b"data")
        assert exc.value.status_code == 400


def test_s3_failure_modes_return_safe_http_errors() -> None:
    client = MagicMock()
    client.put_object.side_effect = RuntimeError("internal aws creds error")
    client.get_object.side_effect = _FakeNoSuchKeyError("missing")
    client.delete_object.side_effect = RuntimeError("access denied")
    client.generate_presigned_url.side_effect = RuntimeError("signing failed")

    s3 = S3StorageBackend(bucket="acadly-private", client=client)

    with pytest.raises(HTTPException) as put_exc:
        s3.save("orders/1/a.pdf", b"%PDF-1.4")
    assert put_exc.value.status_code == 503
    assert "creds" not in str(put_exc.value.detail).lower()

    with pytest.raises(HTTPException) as get_404:
        s3.read("orders/1/missing.pdf")
    assert get_404.value.status_code == 404

    with pytest.raises(HTTPException) as del_exc:
        s3.delete("orders/1/a.pdf")
    assert del_exc.value.status_code == 503

    with pytest.raises(HTTPException) as ttl_exc:
        s3.generate_presigned_download_url("orders/1/a.pdf", expires_in=99999)
    assert ttl_exc.value.status_code == 400

    with pytest.raises(HTTPException) as pre_exc:
        s3.generate_presigned_download_url("orders/1/a.pdf", expires_in=120)
    assert pre_exc.value.status_code == 503


def test_clamav_timeout_malformed_and_production_fail_closed() -> None:
    scanner = ClamAVSocketScanner(host="clamd.internal", port=3310, timeout_seconds=1.0)

    with patch("socket.create_connection", side_effect=TimeoutError("secret-host:3310")):
        res = scanner.scan(b"safe-data")
        assert res.status == FileScanStatus.SCAN_FAILED
        assert "secret-host" not in res.detail

    # Fragmented incomplete response without terminator must fail closed
    sock = MagicMock()
    sock.recv.side_effect = [b"stream: O", b""]
    cm = MagicMock()
    cm.__enter__.return_value = sock
    cm.__exit__.return_value = False
    with patch("socket.create_connection", return_value=cm):
        res_inc = scanner.scan(b"safe-data")
        assert res_inc.status == FileScanStatus.SCAN_FAILED

    # Production environment rejects unconfigured scanner with 503
    prod_settings = Settings(app_env="production", malware_scan_enabled=False)
    with pytest.raises(HTTPException) as exc_prod:
        scan_upload_or_reject(
            b"safe-data", settings=prod_settings, scanner=UnconfiguredMalwareScanner()
        )
    assert exc_prod.value.status_code == 503

    # Infected result rejects with 422
    inf_scanner = MagicMock()
    inf_scanner.scan.return_value = ScanResult(
        status=FileScanStatus.INFECTED,
        engine="clamav",
        detail="stream: Eicar-Test-Signature FOUND",
        scanned_at=None,
    )
    with pytest.raises(HTTPException) as exc_inf:
        scan_upload_or_reject(b"dummy", settings=prod_settings, scanner=inf_scanner)
    assert exc_inf.value.status_code == 422
