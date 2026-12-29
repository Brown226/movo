"""Shared RapidOCR runtime with bounded ONNX threads and serialized inference."""

from __future__ import annotations

import os
import threading
from functools import lru_cache
from typing import Any

from app.core.config import settings


def clamp_onnx_threads(value: int | None, cpu_count: int | None = None) -> int:
    """Clamp a thread count into [1, cpu_count] because RapidOCR ignores values outside it."""
    cpus = max(1, int(cpu_count if cpu_count is not None else (os.cpu_count() or 1)))
    try:
        parsed = int(value if value is not None else 1)
    except (TypeError, ValueError):
        parsed = 1
    return max(1, min(parsed, cpus))


def onnx_thread_params(
    intra_op: int | None = None,
    inter_op: int | None = None,
    *,
    cpu_count: int | None = None,
) -> dict[str, int]:
    intra = clamp_onnx_threads(
        settings.ocr_intra_op_threads if intra_op is None else intra_op,
        cpu_count,
    )
    inter = clamp_onnx_threads(
        settings.ocr_inter_op_threads if inter_op is None else inter_op,
        cpu_count,
    )
    return {
        "EngineConfig.onnxruntime.intra_op_num_threads": intra,
        "EngineConfig.onnxruntime.inter_op_num_threads": inter,
    }


def apply_process_thread_defaults() -> None:
    """Set conservative native math thread defaults without overriding explicit env vars."""
    intra = str(clamp_onnx_threads(settings.ocr_intra_op_threads))
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ.setdefault(key, intra)
    os.environ.setdefault("DOCLING_NUM_THREADS", intra)


apply_process_thread_defaults()


class LockedOcrEngine:
    """Wrap a shared RapidOCR engine so inference runs one call at a time per process."""

    def __init__(self, engine: Any) -> None:
        self._engine = engine
        self._lock = threading.Lock()

    def __call__(self, input_content: Any, **kwargs: Any) -> Any:
        with self._lock:
            return self._engine(input_content, **kwargs)


@lru_cache(maxsize=1)
def shared_ocr_engine() -> LockedOcrEngine:
    """Return the single process-wide RapidOCR wrapper (one model set in RAM)."""
    apply_process_thread_defaults()
    from rapidocr import RapidOCR

    return LockedOcrEngine(RapidOCR(params=onnx_thread_params()))
