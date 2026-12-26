# Document Parser development rules

## Code language

- Use English for identifiers, variable and function names, class names, comments, docstrings, log messages, test names, and internal keys.
- Do not use Chinese text as an identifier, code comment, or translation key.
- Keep translation keys stable and in English. Put user-facing Chinese in localization or other explicit presentation data, with an English translation.
- When editing existing code, do not add new Chinese code annotations; update nearby annotations when practical.

## Module boundaries

- Do not create or expand giant files. Separate parsing formats, extraction stages, and shared utilities into focused modules.
- Keep entry points thin and define clear interfaces between parsing stages.
- When changing a large existing file, extract the affected responsibility instead of adding another large block. Preserve behavior and run relevant tests.

## Offline image packaging

- This service produces one image, `movo-document-parser`, used by both `document-api` and `document-worker`. It is required for document parsing, Office/PDF preview conversion (LibreOffice), RAG indexing, Wiki generation, and knowledge graph generation. The platform can start without it, but knowledge previews and retrieval will not work.
- The fork's diff against `upstream/main` in this directory is only two Dockerfile lines (pip `timeout 120` and `retries 10` for flaky build networks). No application code under `app/` has been modified, so the official CN image `registry.cn-beijing.aliyuncs.com/himovo-cn/movo-document-parser:latest` is runtime-equivalent and should be used for offline packages instead of rebuilding from source.
- Only rebuild from source when `app/` changes. If a source build is needed, pass the CN mirror args explicitly: `MOVO_HF_ENDPOINT=https://hf-mirror.com`, `MOVO_HF_TIMEOUT=300`, `MOVO_APT_MIRROR=https://mirrors.huaweicloud.com/repository/debian`, `MOVO_APT_SECURITY_MIRROR=https://mirrors.huaweicloud.com/repository/debian-security`, `MOVO_PYPI_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple/` (Huawei PyPI returns 429), and `PYTORCH_CPU_INDEX_URL=https://download.pytorch.org/whl/cpu`. `docker-compose.build.yml` does not pass the HF args.
- Export with `docker save` + `gzip`, then verify with `gzip -t` and the `RepoTags` entry in `manifest.json`. Import on the target host with `docker load -i <package>.tar.gz`.
- Fork-specific images that must be built from this repository: `movo-user-web`, `movo-admin-web`, `movo-chat-api`, `movo-admin-api`, `movo-dsh-runtime-host`. The remaining MOVO images (`movo-document-parser`, `movo-sandbox-manager`, `movo-sandbox-script`, `movo-gateway`, `movo-sandbox-egress`) track upstream unless the sandbox runtime itself changes.
- `movo-sandbox-script` is rebuilt from this repository when sandbox dependencies change: it adds LibreOffice, Pandoc, FFmpeg, Poppler, Ghostscript, Tesseract (with Chinese data), ImageMagick, Noto CJK fonts and the Python packages in `services/chat-api/requirements-sandbox.txt` (matplotlib, seaborn, reportlab, PyMuPDF, XlsxWriter, etc.) on top of the upstream runtime. Build it with `docker build -f services/chat-api/Dockerfile.sandbox-script --build-arg MOVO_PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple/ --build-arg MOVO_APT_MIRROR=http://mirrors.aliyun.com -t <prefix>-sandbox-script:latest services/chat-api`; if Docker Hub metadata is unreachable, pass `--build-arg NODE_RUNTIME_IMAGE=docker.1ms.run/library/node:22-bookworm-slim`.
- `movo-sandbox-manager` is rebuilt from this repository when task resource limits change. Limits are configurable through `MOVO_SANDBOX_TASK_MEMORY_MB` (default 1024), `MOVO_SANDBOX_TASK_CPUS` (default 1) and `MOVO_SANDBOX_TASK_TMPFS_MB` (default 64); build it with `docker build -f services/sandbox-manager/Dockerfile --build-arg MOVO_PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple/ -t <prefix>-sandbox-manager:latest services/sandbox-manager`.
