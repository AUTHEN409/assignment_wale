"""Verification test for Vercel Services configuration (vercel.json) and FastAPI entrypoint."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import app as fastapi_app


def test_vercel_services_config_and_fastapi_entrypoint() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    vercel_json = repo_root / "vercel.json"
    backend_py_ver = repo_root / "backend" / ".python-version"
    backend_req = repo_root / "backend" / "requirements.txt"

    assert vercel_json.is_file()
    assert backend_py_ver.is_file()
    assert backend_py_ver.read_text(encoding="utf-8").strip() == "3.12"
    assert backend_req.is_file()

    cfg = json.loads(vercel_json.read_text(encoding="utf-8"))
    assert "experimentalServices" not in cfg, "Must use stable services key, not legacy format"
    assert "services" in cfg

    fe = cfg["services"]["frontend"]
    be = cfg["services"]["backend"]
    assert fe["root"] == "frontend/"
    assert fe["framework"] == "nextjs"
    assert be["root"] == "backend/"
    assert be["framework"] == "fastapi"
    assert be["entrypoint"] == "app.main:app"

    rewrites = cfg["rewrites"]
    assert any(
        r["source"] == "/api/v1/:path*" and r["destination"] == {"service": "backend"}
        for r in rewrites
    )
    assert any(
        r["source"] == "/(.*)" and r["destination"] == {"service": "frontend"}
        for r in rewrites
    )

    assert isinstance(fastapi_app, FastAPI)
    with TestClient(fastapi_app) as client:
        live = client.get("/api/v1/health/live")
        assert live.status_code == 200
        assert live.json()["status"] == "alive"
