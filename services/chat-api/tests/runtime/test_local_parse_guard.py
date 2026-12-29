from __future__ import annotations

import asyncio
import threading
import time
from types import SimpleNamespace

import pytest

from app.services.document_parser import DocumentParserService
from app.services.local_parse_guard import LocalParseBusyError, _semaphore_for, run_guarded_local_parse


def test_run_guarded_local_parse_runs_in_worker_thread_and_bounds_concurrency(monkeypatch):
    monkeypatch.setenv("MOVO_CHAT_LOCAL_PARSE_CONCURRENCY", "3")
    monkeypatch.setenv("MOVO_CHAT_LOCAL_PARSE_ACQUIRE_TIMEOUT_SECONDS", "10")

    active = 0
    max_active = 0
    threads_seen = set()
    lock = threading.Lock()

    def job():
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
            threads_seen.add(threading.current_thread().name)
        time.sleep(0.03)
        with lock:
            active -= 1
        return threading.current_thread().name

    async def main():
        return await asyncio.gather(*(run_guarded_local_parse(job) for _ in range(15)))

    results = asyncio.run(main())
    assert len(results) == 15
    assert max_active <= 3
    assert max_active >= 2
    assert all("MainThread" not in name for name in threads_seen)


def test_run_guarded_local_parse_releases_slot_on_exception_and_timeout(monkeypatch):
    limit = 7919  # dedicated semaphore bucket so no other test interferes
    monkeypatch.setenv("MOVO_CHAT_LOCAL_PARSE_CONCURRENCY", str(limit))
    monkeypatch.setenv("MOVO_CHAT_LOCAL_PARSE_ACQUIRE_TIMEOUT_SECONDS", "0.2")

    def bad():
        raise ValueError("parse failed")

    for _ in range(3):
        with pytest.raises(ValueError):
            asyncio.run(run_guarded_local_parse(bad))

    # Semaphore was released every time; a further call still succeeds quickly.
    assert asyncio.run(run_guarded_local_parse(lambda: "fine")) == "fine"

    # Hold all slots manually, verify bounded wait raises LocalParseBusyError (no hang).
    sem = _semaphore_for(limit)
    acquired = 0
    try:
        while acquired < limit:
            assert sem.acquire(blocking=False)
            acquired += 1
        with pytest.raises(LocalParseBusyError):
            asyncio.run(run_guarded_local_parse(lambda: "never runs"))
    finally:
        for _ in range(acquired):
            sem.release()


def test_object_local_parse_offloads_read_and_parse_and_preserves_contract(monkeypatch):
    service = DocumentParserService()
    monkeypatch.setattr(service._settings, "STORAGE_BACKEND", "local")

    class _Uploader:
        def read_bytes(self, path):
            assert path == "knowledge/a.csv"
            return b"name,role\nLin,Engineer\n"

    monkeypatch.setattr("app.services.document_parser.AliyunOSSUploader", _Uploader)
    result = asyncio.run(service._local_parse_object_path(object_path="knowledge/a.csv", filename="a.csv"))
    assert result["ok"] is True
    assert result["parser"] == "local_csv_object"
    assert result["source_url"] == "object://knowledge/a.csv"
    assert result["filename"] == "a.csv"
    assert "Engineer" in result["markdown"]


def test_object_local_parse_preserves_thread_offload_and_error_fallback(monkeypatch):
    service = DocumentParserService()
    monkeypatch.setattr(service._settings, "STORAGE_BACKEND", "local")

    class _Uploader:
        def read_bytes(self, path):
            return b"data"

    monkeypatch.setattr("app.services.document_parser.AliyunOSSUploader", _Uploader)
    calls = []

    def fake_parse(content, **kwargs):
        calls.append((threading.current_thread().name, kwargs))
        return {"ok": True, "parser": kwargs["parser_suffix"]}

    monkeypatch.setattr(service, "_parse_local_bytes", fake_parse)
    out = asyncio.run(service._local_parse_object_path(object_path="x/a.pptx", filename="a.pptx"))
    assert out == {"ok": True, "parser": "_object"}
    assert "MainThread" not in calls[0][0]
    assert calls[0][1]["parser_suffix"] == "_object"
    assert calls[0][1]["user_id"] == "document-parser"
    assert calls[0][1]["source_url"] == "object://x/a.pptx"

    def boom(*_args, **_kwargs):
        raise RuntimeError("broken file")

    monkeypatch.setattr(service, "_parse_local_bytes", boom)
    err = asyncio.run(service._local_parse_object_path(object_path="x/a.docx", filename="a.docx"))
    assert err["ok"] is False
    assert err["error"] == "broken file"
    assert err["parser"] == "local_docx_object"
    assert err["source_url"] == "object://x/a.docx"


def test_url_fallback_offloads_and_preserves_user_and_parser_fields(monkeypatch):
    service = DocumentParserService()
    seen_kwargs = []

    class _Resp:
        status_code = 200
        content = b"name,role\nMei,Designer\n"

    class _Client:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_exc):
            return False

        async def get(self, _url):
            return _Resp()

    monkeypatch.setattr("app.services.document_parser.httpx.AsyncClient", _Client)

    def fake_parse(content, **kwargs):
        assert content == b"name,role\nMei,Designer\n"
        assert threading.current_thread().name != "MainThread"
        seen_kwargs.append(kwargs)
        return {"ok": True, "parser": f"local_{kwargs['ext']}", "source_url": kwargs["source_url"]}

    monkeypatch.setattr(service, "_parse_local_bytes", fake_parse)
    out = asyncio.run(service._local_parse_fallback(
        document={"user_id": "  user-42  "},
        source_url="http://files.local/a.tsv",
        filename="a.tsv",
        timeout_seconds=30,
    ))
    assert out == {"ok": True, "parser": "local_tsv", "source_url": "http://files.local/a.tsv"}
    assert seen_kwargs[0]["user_id"] == "user-42"
    assert seen_kwargs[0]["parser_suffix"] == ""
