from __future__ import annotations

import importlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from celery.exceptions import SoftTimeLimitExceeded
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import verify_service_token


def _fake_pdf_page(*, native_text: str, images: list[tuple[int, int, str]] | None, xobject_entries: dict | None = None):
    class _Page:
        def __init__(self):
            self.images = [object()] if (images or xobject_entries) else []

        def extract_text(self):
            return native_text

        def __getitem__(self, key):
            if key != "/Resources":
                raise KeyError(key)
            return {"/XObject": xobject_entries if xobject_entries is not None else {}}

    return _Page()


class _XObject(dict):
    def get_object(self):
        return self


def _image_obj(width: int, height: int):
    return _XObject({"/Subtype": "/Image", "/Width": width, "/Height": height})


def test_onnx_thread_params_clamp_to_cpu_bounds(monkeypatch):
    from app.services.ocr_runtime import clamp_onnx_threads, onnx_thread_params

    assert clamp_onnx_threads(0, 8) == 1
    assert clamp_onnx_threads(-4, 8) == 1
    assert clamp_onnx_threads(64, 8) == 8
    assert clamp_onnx_threads(3, 8) == 3

    monkeypatch.setattr(settings, "ocr_intra_op_threads", 999)
    monkeypatch.setattr(settings, "ocr_inter_op_threads", 0)
    params = onnx_thread_params(cpu_count=4)
    assert params["EngineConfig.onnxruntime.intra_op_num_threads"] == 4
    assert params["EngineConfig.onnxruntime.inter_op_num_threads"] == 1


def test_shared_ocr_engine_is_singleton_and_serializes_threads(monkeypatch):
    import rapidocr

    from app.services.ocr_runtime import shared_ocr_engine

    state = {"built": 0, "active": 0, "max_active": 0}
    lock = threading.Lock()

    class _Engine:
        def __call__(self, _image, **_kwargs):
            with lock:
                state["active"] += 1
                state["max_active"] = max(state["max_active"], state["active"])
            time.sleep(0.01)
            with lock:
                state["active"] -= 1
            return "ok"

    def _factory(**kwargs):
        state["built"] += 1
        assert "params" in kwargs
        return _Engine()

    shared_ocr_engine.cache_clear()
    monkeypatch.setattr(rapidocr, "RapidOCR", _factory)
    try:
        e1 = shared_ocr_engine()
        e2 = shared_ocr_engine()
        assert e1 is e2
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: e1(b"img"), range(16)))
        assert results == ["ok"] * 16
        assert state["built"] == 1
        assert state["max_active"] == 1
    finally:
        shared_ocr_engine.cache_clear()


def test_pdf_page_and_office_and_standalone_image_share_one_ocr_engine(monkeypatch):
    from app.services import document_parsing_service as dps
    from app.services import office_image_ocr, pdf_page_ocr
    from app.services.ocr_runtime import shared_ocr_engine

    shared_ocr_engine.cache_clear()
    import rapidocr

    created = []

    class _FakeRapid:
        def __call__(self, _input, **_kwargs):
            return SimpleNamespace(txts=["Hello world"], scores=[0.98], boxes=[])

    monkeypatch.setattr(rapidocr, "RapidOCR", lambda **kwargs: (created.append(kwargs) or _FakeRapid()))
    try:
        assert pdf_page_ocr._ocr_engine() is office_image_ocr._ocr_engine() is shared_ocr_engine()
        assert len(created) == 1

        monkeypatch.setattr(dps.importlib_util, "find_spec", lambda name: object() if name == "rapidocr" else None)
        parsed = dps.parse_image_with_ocr(Path("scan.png"), "png")
        assert parsed.markdown == "Hello world"
        assert len(created) == 1
    finally:
        shared_ocr_engine.cache_clear()


def test_office_streaming_plan_matches_inventory_and_never_loads_all(tmp_path, monkeypatch):
    from PIL import Image
    from pptx import Presentation
    from pptx.util import Inches
    from app.services.office_image_sources import inspect_office_images, plan_office_images
    from app.services.office_image_ocr import add_office_image_ocr
    from app.services.document_parsing_service import ParsedDocument

    prs = Presentation()
    for idx, color in enumerate(((200, 30, 30), (30, 200, 30)), start=1):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        img_path = tmp_path / f"img{idx}.png"
        canvas = Image.new("RGB", (320, 120), "white")
        for x in range(30, 240):
            for y in range(30, 70):
                if (x + y) % 7 < 3:
                    canvas.putpixel((x, y), color)
        canvas.save(img_path)
        slide.shapes.add_picture(str(img_path), Inches(1), Inches(1), width=Inches(4))
    deck = tmp_path / "deck.pptx"
    prs.save(str(deck))

    inventory = inspect_office_images(deck)
    plan = plan_office_images(deck)
    key_ref = lambda r: (r.page_no is None, r.page_no or 0, r.media_path)
    key_img = lambda i: (i.page_no is None, i.page_no or 0, i.media_path)
    refs_sorted = sorted(plan.images, key=key_ref)
    imgs_sorted = sorted(inventory.images, key=key_img)
    assert len(refs_sorted) == len(imgs_sorted) > 0
    for ref, img in zip(refs_sorted, imgs_sorted):
        assert (ref.media_path, ref.locations, ref.page_no) == (img.media_path, img.locations, img.page_no)
        assert not hasattr(ref, "data")

    import app.services.office_image_sources as sources

    monkeypatch.setattr(sources, "inspect_office_images", lambda _p: (_ for _ in ()).throw(AssertionError("eager inventory load is forbidden")))
    import app.services.office_image_ocr as ocr_mod

    monkeypatch.setattr(ocr_mod, "_ocr_engine", lambda: lambda _: SimpleNamespace(txts=["Diagram Label"], scores=[0.98]))
    base = ParsedDocument(markdown="# Deck", raw={}, raw_chunks=[], rag_chunks=[])
    enriched = add_office_image_ocr(base, deck, "pptx")
    meta = enriched.raw["movoOfficeImageOcr"]
    assert set(meta.keys()) == {"embeddedImageCount", "recognizedImageCount", "unreadableImageParts", "unsupportedImageParts"}
    assert meta["embeddedImageCount"] == len(inventory.images)
    assert meta["unsupportedImageParts"] == list(inventory.unsupported_media_paths)


def test_pdf_image_filter_skips_only_provable_small_decorative_images():
    from app.services.pdf_image_filter import should_run_secondary_ocr

    small = _image_obj(80, 80)
    large = _image_obj(2400, 1600)
    form = _XObject({"/Subtype": "/Form", "/Width": 10, "/Height": 10})

    assert should_run_secondary_ocr(_fake_pdf_page(native_text="text", images=[], xobject_entries={"/Im0": small}), min_pixels=200000, min_side=1200) is False
    assert should_run_secondary_ocr(_fake_pdf_page(native_text="text", images=[], xobject_entries={"/Im0": small, "/Im1": large}), min_pixels=200000, min_side=1200) is True
    assert should_run_secondary_ocr(_fake_pdf_page(native_text="text", images=[], xobject_entries={"/Form0": form}), min_pixels=200000, min_side=1200) is True
    assert should_run_secondary_ocr(SimpleNamespace(images=[object()], extract_text=lambda: "x"), min_pixels=200000, min_side=1200) is True
    assert should_run_secondary_ocr(_fake_pdf_page(native_text="text", images=[], xobject_entries={}), min_pixels=200000, min_side=1200) is True
    assert should_run_secondary_ocr(_fake_pdf_page(native_text="text", images=[], xobject_entries={"/Im0": small}), min_pixels=0, min_side=1200) is True


def test_pdf_recovery_skips_decorative_ocr_but_still_ocr_large_images(monkeypatch):
    import pypdf
    from app.services import pdf_page_ocr
    from app.services.pdf_text_recovery import supplement_pdf_chunks

    calls = []

    def fake_ocr(path, page_no):
        calls.append((str(path), page_no))
        return "Diagram label from OCR"

    monkeypatch.setattr(pdf_page_ocr, "extract_page_ocr_text", fake_ocr)

    small_page = _fake_pdf_page(native_text="Page body text", images=[], xobject_entries={"/Im0": _image_obj(60, 60)})
    monkeypatch.setattr(pypdf, "PdfReader", lambda _: SimpleNamespace(pages=[small_page]))
    chunks, quality = supplement_pdf_chunks(Path("small.pdf"), [{"text": "Page body text", "pageNo": 1}])
    assert calls == []
    assert quality["pages"][0]["ocrAttempted"] is False
    assert quality["ocrSkippedSmallImagePages"] == [1]
    assert any("Page body text" in c["text"] for c in chunks)

    big_page = _fake_pdf_page(native_text="Page body text", images=[], xobject_entries={"/Im0": _image_obj(2400, 1600)})
    monkeypatch.setattr(pypdf, "PdfReader", lambda _: SimpleNamespace(pages=[big_page]))
    chunks, quality = supplement_pdf_chunks(Path("big.pdf"), [{"text": "Page body text", "pageNo": 1}])
    assert len(calls) == 1
    assert quality["pages"][0]["ocrAttempted"] is True
    assert quality["ocrSkippedSmallImagePages"] == []
    assert any("Diagram label from OCR" in c["text"] for c in chunks)


def test_docling_converter_cache_reuses_instances_and_bounds_threads(monkeypatch):
    import docling.document_converter as dc_module
    from docling.datamodel.base_models import InputFormat
    from app.services.docling_converter_cache import clear_docling_converter_cache, get_docling_converter
    from app.services.docling_runtime import pdf_pipeline_options

    created = []

    class _FakeConverter:
        def __init__(self, **kwargs):
            self.kwargs = kwargs
            created.append(kwargs)

    monkeypatch.setattr(dc_module, "DocumentConverter", _FakeConverter)
    monkeypatch.setattr(settings, "ocr_intra_op_threads", 2)
    monkeypatch.setattr(settings, "ocr_inter_op_threads", 1)
    clear_docling_converter_cache()
    try:
        opt1 = pdf_pipeline_options()
        assert opt1.accelerator_options.num_threads == 2

        policy_a = SimpleNamespace(force_full_page_ocr=False, page_count=5, image_ocr_pages=[])
        policy_b = SimpleNamespace(force_full_page_ocr=False, page_count=99, image_ocr_pages=[2])
        c1 = get_docling_converter("pdf", pdf_ocr_policy=policy_a)
        c2 = get_docling_converter("pdf", pdf_ocr_policy=policy_b)
        assert c1 is c2, "same force_full_page_ocr mode must reuse one converter"
        assert len(created) == 1

        pdf_opt = created[0]["format_options"][InputFormat.PDF].pipeline_options
        rp = pdf_opt.ocr_options.rapidocr_params
        assert rp["EngineConfig.onnxruntime.intra_op_num_threads"] == 2
        assert rp["EngineConfig.onnxruntime.inter_op_num_threads"] == 1
        assert pdf_opt.accelerator_options.num_threads == 2

        c3 = get_docling_converter("pdf", pdf_ocr_policy=SimpleNamespace(force_full_page_ocr=True, page_count=2, image_ocr_pages=[1, 2]))
        assert c3 is not c1
        assert len(created) == 2

        d1 = get_docling_converter("docx")
        d2 = get_docling_converter("docx")
        assert d1 is d2
        assert len(created) == 3
    finally:
        clear_docling_converter_cache()


def test_celery_settings_prevent_requeue_loops_and_bound_recycling():
    from app.workers.celery_app import celery_app, resolve_task_queue

    conf = celery_app.conf
    assert conf.task_acks_late is True
    assert conf.task_reject_on_worker_lost is False
    assert conf.task_acks_on_timeout is True
    assert conf.worker_max_tasks_per_child == 10
    assert conf.worker_max_memory_per_child == 2097152
    assert conf.task_soft_time_limit == 3600
    assert conf.task_time_limit > conf.task_soft_time_limit
    assert conf.broker_transport_options["visibility_timeout"] > conf.task_time_limit
    assert resolve_task_queue("document.parse") == "document_processing"
    assert resolve_task_queue("document.index") == "document_processing"


def test_optional_background_queue_routes_only_secondary_tasks(monkeypatch):
    from app.workers.celery_app import BACKGROUND_TASK_NAMES, resolve_task_queue

    monkeypatch.setattr(settings, "background_celery_queue", "background_jobs")
    assert resolve_task_queue("document.parse") == "document_processing"
    for name in BACKGROUND_TASK_NAMES:
        assert resolve_task_queue(name) == "background_jobs"


def test_entrypoint_worker_queues_and_bash_syntax(tmp_path):
    entrypoint = Path(__file__).resolve().parents[1] / "entrypoint.sh"
    subprocess.run(["bash", "-n", str(entrypoint)], check=True)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake_celery = bin_dir / "celery"
    fake_celery.write_text('#!/usr/bin/env bash\nprintf "ARGS:%s\\n" "$*"\n', encoding="utf-8")
    fake_celery.chmod(0o755)

    base_env = {
        "PATH": f"{bin_dir}:{os.environ.get('PATH', '/usr/bin:/bin')}",
        "ASKAI_RUNTIME_SECRETS_FILE": str(tmp_path / "nonexistent.env"),
        "HOME": str(tmp_path),
    }

    def run_worker(extra: dict[str, str]) -> str:
        env = dict(base_env)
        env.update(extra)
        out = subprocess.run(["bash", str(entrypoint), "worker"], env=env, capture_output=True, text=True, check=True)
        return out.stdout.strip()

    assert "--queues=document_processing" in run_worker({})
    assert "--queues=document_processing,bg_jobs" in run_worker({"MOVO_DOC_PROCESSING_BACKGROUND_CELERY_QUEUE": "bg_jobs"})
    assert "--queues=explicit_q" in run_worker({"MOVO_DOC_PROCESSING_WORKER_QUEUES": "explicit_q", "MOVO_DOC_PROCESSING_BACKGROUND_CELERY_QUEUE": "bg_jobs"})


@pytest.mark.parametrize(
    "module_path,task_attr,run_name,callback_name,payload,runner_call",
    [
        (
            "app.tasks.document_parsing", "document_parse_task", "run_document_parse", "post_parse_failure_callback",
            {"documentId": "doc1", "source": {"storageType": "local", "storageKey": "uploads/a.pdf", "filename": "a.pdf"},
             "artifacts": {"storageType": "local", "storagePrefix": "artifacts/doc1"},
             "callback": {"url": "http://callback.local/hook", "token": "tok"}},
            ("job_parse_1",),
        ),
        (
            "app.tasks.document_indexing", "document_index_task", "run_document_index", "post_index_failure_callback",
            {"documentId": "doc1", "callback": {"url": "http://callback.local/hook", "token": "tok"}},
            ("job_index_1",),
        ),
        (
            "app.tasks.preview_conversion", "preview_convert_task", "run_preview_conversion", "post_preview_failure_callback",
            {"documentId": "doc1", "source": {"storageType": "local", "storageKey": "uploads/a.docx", "filename": "a.docx"},
             "target": {"storageType": "local", "storageKey": "previews/a.pdf", "filename": "a.pdf"},
             "callback": {"url": "http://callback.local/hook", "token": "tok"}},
            ("job_prev_1",),
        ),
    ],
)
def test_document_tasks_soft_timeout_fails_job_without_retry(module_path, task_attr, run_name, callback_name, payload, runner_call, monkeypatch):
    mod = importlib.import_module(module_path)
    task = getattr(mod, task_attr)

    failures = []
    callbacks = []
    monkeypatch.setattr(mod, "mark_job_running", lambda *_a, **_k: None)
    monkeypatch.setattr(mod, "mark_job_failed", lambda job_id, msg: failures.append((job_id, msg)))
    monkeypatch.setattr(mod, callback_name, lambda *args: callbacks.append(args))

    def boom(*_a, **_k):
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(mod, run_name, boom)
    monkeypatch.setattr(task, "retry", lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("soft timeout must not retry")))

    import uuid
    with pytest.raises(SoftTimeLimitExceeded):
        task.apply(args=[runner_call[0], payload], task_id="soft_test_" + uuid.uuid4().hex, throw=True)

    assert len(failures) == 1
    assert failures[0][0] == runner_call[0]
    assert "soft time limit" in failures[0][1]
    assert len(callbacks) == 1


def test_generation_retry_policy_rejects_soft_timeout():
    from app.services.model_request_error import ModelRequestError, retryable_generation_error

    assert retryable_generation_error(SoftTimeLimitExceeded()) is False
    assert retryable_generation_error(RuntimeError("temporary")) is True
    assert retryable_generation_error(ModelRequestError(402)) is False
    assert retryable_generation_error(ModelRequestError(503)) is True


def test_wiki_and_graph_tasks_do_not_retry_soft_timeout(monkeypatch):
    import mongomock

    sys.modules.setdefault("app.services.wiki_pipeline", SimpleNamespace(generate_wiki=lambda *a, **k: 0))
    wg = importlib.import_module("app.tasks.wiki_generation")
    gg = importlib.import_module("app.tasks.graph_generation")

    db = mongomock.MongoClient().soft_timeout_test
    db.knowledge_documents.insert_one({"_id": "d1", "main_id": "m1", "scope": "organization", "status": "indexed", "active_generation_id": "g1", "deleted_at": None})
    db.knowledge_document_settings.insert_one({"main_id": "m1", "kind": "knowledge", "config": {"wiki": {"enabled": True}, "graph": {"enabled": True}}})
    monkeypatch.setattr(wg, "get_db", lambda: db)
    monkeypatch.setattr(gg, "get_db", lambda: db)

    def boom(*_a, **_k):
        raise SoftTimeLimitExceeded()

    monkeypatch.setattr(wg, "generate_wiki", boom)
    monkeypatch.setattr(gg, "extract_graph", boom)
    monkeypatch.setattr(gg, "load_chunks", lambda *_a, **_k: [{"text": "chunk"}])
    fail_retry = lambda *_a, **_k: (_ for _ in ()).throw(AssertionError("must not retry soft timeout"))
    monkeypatch.setattr(wg.wiki_generation_task, "retry", fail_retry)
    monkeypatch.setattr(gg.graph_generation_task, "retry", fail_retry)

    with pytest.raises(SoftTimeLimitExceeded):
        wg.wiki_generation_task.apply(args=["m1", "d1", "g1", {}], throw=True)
    assert db.knowledge_documents.find_one({"_id": "d1"})["wiki_status"] == "failed"

    with pytest.raises(SoftTimeLimitExceeded):
        gg.graph_generation_task.apply(args=["m1", "d1", "g1", {"graph": {"modelInstanceId": "model-1"}}], throw=True)
    assert db.knowledge_documents.find_one({"_id": "d1"})["graph_status"] == "failed"


def test_parse_markdown_endpoint_returns_429_when_busy_and_422_on_error(monkeypatch):
    from app.api.routes import document_parsing as parse_routes
    from app.services.sync_parse_guard import sync_parse_semaphore

    app = FastAPI()
    app.include_router(parse_routes.router)
    app.dependency_overrides[verify_service_token] = lambda: None

    result_payload = {"markdown": "parsed ok", "raw": {}, "rawChunks": [], "ragChunks": [], "parser": "docling", "markdownChars": 9}
    monkeypatch.setattr(parse_routes, "parse_markdown_sync", lambda _payload: result_payload)
    monkeypatch.setattr(settings, "sync_parse_max_concurrency", 1)
    monkeypatch.setattr(settings, "sync_parse_acquire_timeout_seconds", 0)

    body = {"source": {"storageType": "local", "storageKey": "uploads/sample.pdf", "filename": "sample.pdf", "mimeType": "application/pdf"}}
    sem = sync_parse_semaphore()
    assert sem.acquire(blocking=False)
    try:
        with TestClient(app) as client:
            busy = client.post("/documents/parse-markdown", json=body)
            assert busy.status_code == 429
            assert busy.headers.get("retry-after") == "10"
    finally:
        sem.release()

    with TestClient(app) as client:
        ok = client.post("/documents/parse-markdown", json=body)
        assert ok.status_code == 200
        assert ok.json()["markdown"] == "parsed ok"

        def broken(_payload):
            raise RuntimeError("parser exploded")

        monkeypatch.setattr(parse_routes, "parse_markdown_sync", broken)
        err = client.post("/documents/parse-markdown", json=body)
        assert err.status_code == 422


def test_question_index_embeds_and_upserts_in_bounded_batches(monkeypatch):
    import app.services.question_index as qi

    upsert_batches = []
    embed_batches = []

    fake_store = SimpleNamespace(
        ensure_schema=lambda: None,
        upsert_chunks=lambda docs, vecs: upsert_batches.append((len(docs), len(vecs))),
    )
    monkeypatch.setattr(qi, "question_store", lambda _s: fake_store)
    monkeypatch.setattr(qi, "generate_questions", lambda chunk, _cfg: [f"q1 {chunk['chunk_id']}", f"q2 {chunk['chunk_id']}"])

    def fake_embed(texts, _cfg):
        embed_batches.append(len(texts))
        assert len(texts) <= 64
        return [[0.1, 0.2] for _ in texts]

    monkeypatch.setattr(qi, "embed_texts", fake_embed)
    chunks = [{"chunk_id": f"c{i}", "text": f"body {i}"} for i in range(150)]
    total = qi.index_questions(chunks, {"questionGeneration": {"enabled": True}}, object())
    assert total == 300
    assert embed_batches == [64, 64, 64, 64, 44]
    assert sum(n for n, _ in upsert_batches) == 300


def test_json_artifact_writer_streams_equivalent_json_and_cleans_up(tmp_path):
    from app.integrations.storage.local import LocalStorageAdapter
    from app.services.artifact_writer import write_json_artifact, write_text_artifact

    store_dir = tmp_path / "storage"
    storage = LocalStorageAdapter(str(store_dir))
    payload = {"title": "Reactor spec", "rows": [{"n": i, "label": f"val-{i}"} for i in range(2000)]}
    write_json_artifact(storage, "out/parsed.json", payload)
    write_text_artifact(storage, "out/parsed.md", "hello world")

    on_disk = (store_dir / "out" / "parsed.json").read_text(encoding="utf-8")
    assert json.loads(on_disk) == payload
    assert (store_dir / "out" / "parsed.md").read_text(encoding="utf-8") == "hello world"
    leftovers = list(Path(tempfile.gettempdir()).glob("movo-artifact-*"))
    assert leftovers == []


def test_sync_parse_slot_releases_semaphore_after_exception(monkeypatch):
    from app.services.sync_parse_guard import sync_parse_slot

    monkeypatch.setattr(settings, "sync_parse_max_concurrency", 1)
    monkeypatch.setattr(settings, "sync_parse_acquire_timeout_seconds", 0)
    with pytest.raises(RuntimeError):
        with sync_parse_slot():
            raise RuntimeError("inner failure")
    with sync_parse_slot():
        pass
