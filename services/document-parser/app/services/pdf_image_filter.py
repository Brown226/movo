"""Skip secondary PDF page OCR when only provably small decorative images are embedded."""

from __future__ import annotations

from typing import Any


def should_run_secondary_ocr(page: Any, *, min_pixels: int, min_side: int) -> bool:
    """Return True unless every XObject on the page is a small decorative image.

    Any uncertainty (inline images, Form XObjects, missing resources, mock page
    objects, non-image XObjects) returns True so text recall is never weakened.
    Setting min_pixels <= 0 disables the filter entirely.
    """
    if min_pixels <= 0:
        return True
    try:
        resources_ref = page["/Resources"]
    except Exception:
        return True
    resources = _deref(resources_ref)
    if resources is None or not hasattr(resources, "get"):
        return True
    xobjects_ref = resources.get("/XObject")
    if xobjects_ref is None:
        return True
    xobjects = _deref(xobjects_ref)
    if xobjects is None or not hasattr(xobjects, "values"):
        return True
    entries = list(xobjects.values())
    if not entries:
        return True
    for entry in entries:
        obj = _deref(entry)
        if obj is None or not hasattr(obj, "get"):
            return True
        if obj.get("/Subtype") != "/Image":
            return True
        try:
            width = int(obj.get("/Width") or 0)
            height = int(obj.get("/Height") or 0)
        except (TypeError, ValueError):
            return True
        if width <= 0 or height <= 0:
            return True
        if width * height >= min_pixels or max(width, height) >= min_side:
            return True
    return False


def _deref(value: Any) -> Any:
    try:
        if hasattr(value, "get_object"):
            return value.get_object()
        return value
    except Exception:
        return None
