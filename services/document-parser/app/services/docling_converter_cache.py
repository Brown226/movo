"""Process-wide cache and inference lock for Docling DocumentConverter instances."""

from __future__ import annotations

import logging
import sys
import threading
from functools import lru_cache
from importlib import util as importlib_util
from typing import Any

from app.core.config import settings
from app.services.ocr_runtime import onnx_thread_params
from app.services.pdf_ocr_policy import PdfOcrPolicy

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def docling_convert_lock() -> threading.RLock:
    """Serialize convert() calls on shared converter instances across threads."""
    return threading.RLock()


def get_docling_converter(ext: str, *, pdf_ocr_policy: PdfOcrPolicy | None = None) -> Any:
    use_rapidocr = ext == "pdf" and importlib_util.find_spec("onnxruntime") is not None
    force_full_page_ocr = bool(pdf_ocr_policy and pdf_ocr_policy.force_full_page_ocr) if ext == "pdf" else False
    if use_rapidocr:
        logger.info(
            "Using RapidOCR/onnxruntime for PDF parsing (force_full_page_ocr=%s, pages=%s, image_ocr_pages=%s)",
            force_full_page_ocr,
            pdf_ocr_policy.page_count if pdf_ocr_policy else 0,
            sorted(pdf_ocr_policy.image_ocr_pages) if pdf_ocr_policy else [],
        )
    return _cached_docling_converter(ext, force_full_page_ocr, use_rapidocr)


def clear_docling_converter_cache() -> None:
    _cached_docling_converter.cache_clear()


@lru_cache(maxsize=8)
def _cached_docling_converter(ext: str, force_full_page_ocr: bool, use_rapidocr: bool) -> Any:
    if ext != "pdf":
        from docling.document_converter import DocumentConverter  # type: ignore

        return DocumentConverter()

    if not use_rapidocr:
        logger.warning(
            "onnxruntime is not installed in %s; using Docling default OCR for PDF parsing",
            sys.executable,
        )
        from docling.document_converter import DocumentConverter  # type: ignore

        return DocumentConverter()

    try:
        from docling.datamodel.base_models import InputFormat  # type: ignore
        from docling.datamodel.pipeline_options import RapidOcrOptions  # type: ignore
        from docling.document_converter import DocumentConverter, PdfFormatOption  # type: ignore
        from app.services.docling_runtime import pdf_pipeline_options
    except Exception:
        from docling.document_converter import DocumentConverter  # type: ignore

        return DocumentConverter()

    pipeline_options = pdf_pipeline_options()
    pipeline_options.do_ocr = True
    pipeline_options.ocr_options = RapidOcrOptions(
        force_full_page_ocr=force_full_page_ocr,
        lang=["chinese", "english"],
        backend="onnxruntime",
        rapidocr_params=onnx_thread_params(settings.ocr_intra_op_threads, settings.ocr_inter_op_threads),
    )
    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        }
    )
