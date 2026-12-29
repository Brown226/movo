"""Stream large parse artifacts to storage without building whole-file strings in RAM."""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Callable


def write_text_artifact(storage: Any, storage_key: str, text: str) -> None:
    temp_name = _write_temp_file(lambda handle: handle.write(text))
    _upload_and_remove(storage, storage_key, temp_name)


def write_json_artifact(storage: Any, storage_key: str, payload: dict[str, Any]) -> None:
    temp_name = _write_temp_file(
        lambda handle: json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
    )
    _upload_and_remove(storage, storage_key, temp_name)


def _write_temp_file(write_fn: Callable[[Any], Any]) -> str:
    fd, temp_name = tempfile.mkstemp(prefix="movo-artifact-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            write_fn(handle)
        return temp_name
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def _upload_and_remove(storage: Any, storage_key: str, temp_name: str) -> None:
    try:
        with open(temp_name, "rb") as source:
            storage.put_file(source, storage_key)
    finally:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
