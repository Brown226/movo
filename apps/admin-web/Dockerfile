ARG NODE_BUILD_IMAGE=node:20-slim
ARG NGINX_RUNTIME_IMAGE=nginx:1.31.6-trixie
FROM ${NODE_BUILD_IMAGE} AS build

WORKDIR /app

ARG VITE_BASE_PATH=/admin/
ARG VITE_ADMIN_API_BASE_URL=/admin-api
ENV VITE_BASE_PATH=${VITE_BASE_PATH} \
    VITE_ADMIN_API_BASE_URL=${VITE_ADMIN_API_BASE_URL}

COPY package*.json ./
ARG MOVO_NPM_REGISTRY=
RUN if [ -n "${MOVO_NPM_REGISTRY}" ]; then \
        npm config set registry "${MOVO_NPM_REGISTRY}" \
        && npm config set fetch-timeout 60000 \
        && npm config set fetch-retries 5 \
        && npm config set fetch-retry-maxtimeout 60000; \
    fi \
    && npm ci --legacy-peer-deps --fetch-timeout=60000 --fetch-retries=5 --fetch-retry-maxtimeout=60000

COPY . .
RUN npm run build

# Keep this runtime aligned with user-web and gateway. The Debian/glibc variant
# avoids the Alpine musl pwritev2 path rejected by older container hosts.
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

COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
