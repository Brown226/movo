#!/usr/bin/env bash
set -euo pipefail

load_runtime_secrets() {
  local secret_file="${ASKAI_RUNTIME_SECRETS_FILE:-/run/askai-secrets/runtime.env}"
  if [[ -r "${secret_file}" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "${secret_file}"
    set +a
  fi
}

load_runtime_secrets

apply_thread_defaults() {
  local intra="${MOVO_DOC_PROCESSING_OCR_INTRA_OP_THREADS:-2}"
  export OMP_NUM_THREADS="${OMP_NUM_THREADS:-${intra}}"
  export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-${intra}}"
  export MKL_NUM_THREADS="${MKL_NUM_THREADS:-${intra}}"
  export NUMEXPR_NUM_THREADS="${NUMEXPR_NUM_THREADS:-${intra}}"
  export MALLOC_ARENA_MAX="${MALLOC_ARENA_MAX:-2}"
}

worker_queues() {
  local explicit="${MOVO_DOC_PROCESSING_WORKER_QUEUES:-}"
  if [[ -n "${explicit}" ]]; then
    printf '%s' "${explicit}"
    return
  fi
  local primary="${MOVO_DOC_PROCESSING_CELERY_QUEUE:-${ASKAI_DOC_PROCESSING_CELERY_QUEUE:-document_processing}}"
  local background="${MOVO_DOC_PROCESSING_BACKGROUND_CELERY_QUEUE:-}"
  if [[ -n "${background}" ]]; then
    printf '%s,%s' "${primary}" "${background}"
  else
    printf '%s' "${primary}"
  fi
}

apply_thread_defaults

start_worker() {
  celery -A app.workers.celery_app:celery_app worker \
    --loglevel="${CELERY_LOG_LEVEL:-info}" \
    --queues="$(worker_queues)" \
    --concurrency="${MOVO_DOC_PROCESSING_WORKER_CONCURRENCY:-${ASKAI_DOC_PROCESSING_WORKER_CONCURRENCY:-2}}"
}

case "${1:-api}" in
  api)
    exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8200}" --proxy-headers
    ;;
  worker)
    start_worker
    ;;
  all)
    start_worker &
    worker_pid="$!"
    trap 'kill "${worker_pid}" 2>/dev/null || true; wait "${worker_pid}" 2>/dev/null || true' EXIT INT TERM
    uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8200}" --proxy-headers
    ;;
  *)
    exec "$@"
    ;;
esac
