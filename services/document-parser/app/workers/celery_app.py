from __future__ import annotations

from celery import Celery
from kombu import Queue

from app.core.config import settings
from app.services.ocr_runtime import apply_process_thread_defaults

apply_process_thread_defaults()

PARSE_TASK_NAMES = frozenset({"document.parse"})
BACKGROUND_TASK_NAMES = frozenset({
    "document.index",
    "document.preview_convert",
    "wiki.generate",
    "wiki.rebuild_tree",
    "graph.generate",
    "graph.remove",
})


def resolve_task_queue(task_name: str) -> str:
    """Route secondary jobs to an optional background queue while keeping parse primary."""
    primary = str(settings.celery_queue or "document_processing").strip() or "document_processing"
    background = str(settings.background_celery_queue or "").strip()
    if background and task_name in BACKGROUND_TASK_NAMES:
        return background
    return primary


_primary_queue = str(settings.celery_queue or "document_processing").strip() or "document_processing"
_background_queue = str(settings.background_celery_queue or "").strip()
_queue_names = tuple(dict.fromkeys([_primary_queue] + ([_background_queue] if _background_queue else [])))
_soft_time_limit = max(1, int(settings.task_soft_time_limit_seconds))
_hard_time_limit = max(_soft_time_limit + 1, int(settings.task_hard_time_limit_seconds))
_visibility_timeout = max(_hard_time_limit + 300, int(settings.broker_visibility_timeout_seconds))

celery_app = Celery(
    "askai_document_processing",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.preview_conversion", "app.tasks.document_parsing", "app.tasks.document_indexing", "app.tasks.wiki_generation", "app.tasks.graph_generation"],
)

celery_app.conf.update(
    task_default_queue=settings.celery_queue,
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    # With task_acks_late=True, defaults requeue forever after worker-lost (e.g. OOM SIGKILL)
    # or hard time-limit SIGKILL. Disable both to stop crash/requeue loops.
    task_reject_on_worker_lost=False,
    task_acks_on_timeout=True,
    task_queues=tuple(Queue(name) for name in _queue_names),
    task_routes={name: {"queue": resolve_task_queue(name)} for name in (PARSE_TASK_NAMES | BACKGROUND_TASK_NAMES)},
    task_soft_time_limit=_soft_time_limit,
    task_time_limit=_hard_time_limit,
    worker_max_tasks_per_child=(
        int(settings.worker_max_tasks_per_child)
        if int(settings.worker_max_tasks_per_child) > 0
        else None
    ),
    worker_max_memory_per_child=(
        int(settings.worker_max_memory_per_child_kb)
        if int(settings.worker_max_memory_per_child_kb) > 0
        else None
    ),
    broker_transport_options={"visibility_timeout": _visibility_timeout},
)
