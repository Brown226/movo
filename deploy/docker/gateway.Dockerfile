# Keep this runtime aligned with both web images. The Debian/glibc variant avoids
# the Alpine musl pwritev2 path rejected by older container hosts.
ARG NGINX_RUNTIME_IMAGE=nginx:1.31.6-trixie
FROM ${NGINX_RUNTIME_IMAGE}

ARG MOVO_APT_MIRROR=
ARG MOVO_APT_SECURITY_MIRROR=
RUN if [ -n "${MOVO_APT_MIRROR}" ]; then \
        for source_file in /etc/apt/sources.list /etc/apt/sources.list.d/debian.sources; do \
            if [ -f "${source_file}" ]; then \
                sed -i "s|http://deb.debian.org/debian|${MOVO_APT_MIRROR}|g; s|https://deb.debian.org/debian|${MOVO_APT_MIRROR}|g" "${source_file}"; \
                if [ -n "${MOVO_APT_SECURITY_MIRROR}" ]; then \
                    sed -i "s|http://deb.debian.org/debian-security|${MOVO_APT_SECURITY_MIRROR}|g; s|https://deb.debian.org/debian-security|${MOVO_APT_SECURITY_MIRROR}|g" "${source_file}"; \
                fi; \
            fi; \
        done; \
    fi

ARG MOVO_SECURITY_REFRESH=local
RUN test -n "${MOVO_SECURITY_REFRESH}" \
    && apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends curl wget \
    && rm -rf /var/lib/apt/lists/*
