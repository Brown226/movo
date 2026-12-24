"""Only publish recognized failures, never provider bodies or native stack traces."""


import re


_NETWORK_FAILURE = re.compile(
    r"\b(?:ECONNREFUSED|ECONNRESET|EHOSTUNREACH|ENETUNREACH|EAI_AGAIN|ENOTFOUND|"
    r"socket hang up|connection refused|connection reset by peer|model_provider_unreachable)\b|"
    r"all connection attempts failed",
    re.I,
)
_CALLBACK_HINTS = (
    "127.0.0.1:8000",
    "localhost:8000",
    ":8000/internal/dsh",
    "internal/dsh/model",
    "internal/dsh/tools",
    "host.docker.internal:8000",
)
_CONTEXT_OVERFLOW = re.compile(r"context_window_exceeded|context length|maximum context|context overflow", re.I)


def classify_public_failure(message: str) -> tuple[str, str, bool] | None:
    """Return (code, safe_message, retryable) for network-level failures."""
    text = str(message or "")
    if not text or _CONTEXT_OVERFLOW.search(text):
        return None
    lowered = text.lower()
    if "insufficient_quota" in lowered or "insufficient quota" in lowered or "model_quota_exhausted" in lowered:
        return ("INSUFFICIENT_QUOTA", "INSUFFICIENT_QUOTA", False)
    if "model_callback_unreachable" in lowered or "model.callback.unreachable" in lowered:
        return ("MODEL_CALLBACK_UNREACHABLE", "MODEL_CALLBACK_UNREACHABLE", True)
    if "model_provider_unreachable" in lowered or "model.provider.unreachable" in lowered:
        return ("MODEL_PROVIDER_UNREACHABLE", "MODEL_PROVIDER_UNREACHABLE", True)
    if _NETWORK_FAILURE.search(text):
        if any(hint in lowered for hint in _CALLBACK_HINTS):
            return ("MODEL_CALLBACK_UNREACHABLE", "MODEL_CALLBACK_UNREACHABLE", True)
        return ("MODEL_PROVIDER_UNREACHABLE", "MODEL_PROVIDER_UNREACHABLE", True)
    return None


def public_failure_message(message: str) -> str:
    classified = classify_public_failure(message)
    return classified[0] if classified else message


def terminal_failure(reason):
    if not isinstance(reason, dict) or reason.get("kind") != "error":
        return {}
    error = reason.get("error") or reason.get("failure")
    if not isinstance(error, dict):
        return {}
    code = str(error.get("code") or "").upper()
    message = str(error.get("message") or "")
    if code == "MODEL_SWITCH_COMPACTION_FAILED":
        return {"code": code, "message": "Model switch could not prepare history", "retryable": False}
    if "insufficient_quota" in message.lower() or code in {"INSUFFICIENT_QUOTA", "MODEL_QUOTA_EXHAUSTED"}:
        return {"code": "INSUFFICIENT_QUOTA", "message": "Provider quota exhausted", "retryable": False}
    classified = classify_public_failure(message or code)
    if classified:
        return {"code": classified[0], "message": classified[1], "retryable": classified[2]}
    return {}
