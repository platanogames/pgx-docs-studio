from __future__ import annotations

import asyncio

import pytest
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient

import app.main


@pytest.mark.asyncio
async def test_status_endpoint_returns_expected_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app.main.watcher, "start", lambda _cb: None)
    monkeypatch.setattr(app.main.watcher, "stop", lambda: None)

    async with LifespanManager(app.main.app):
        transport = ASGITransport(app=app.main.app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/status")

    assert response.status_code == 200
    payload = response.json()
    assert payload["app"] == app.main.settings.app_title
    assert "modules" in payload
    assert "docs" in payload


@pytest.mark.asyncio
async def test_prepare_doc_endpoint_reports_real_progress(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app.main.watcher, "start", lambda _cb: None)
    monkeypatch.setattr(app.main.watcher, "stop", lambda: None)

    async with LifespanManager(app.main.app):
        transport = ASGITransport(app=app.main.app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            tree_response = await client.get("/api/tree")
            assert tree_response.status_code == 200
            tree = tree_response.json()
            assert tree
            first = tree[0]["chapters"][0]["doc_id"]
            module_id, chapter_id = first.split("/", 1)

            start_response = await client.post(f"/api/docs/{module_id}/{chapter_id}/prepare")
            assert start_response.status_code == 200
            job_id = start_response.json()["job_id"]

            for _ in range(50):
                status_response = await client.get(f"/api/prepare/{job_id}")
                assert status_response.status_code == 200
                status_payload = status_response.json()
                if status_payload["status"] == "completed":
                    assert status_payload["progress"] == 100
                    break
                assert status_payload["status"] in {"queued", "running"}
                await asyncio.sleep(0.03)
            else:
                raise AssertionError("Prepare job did not finish in time")
