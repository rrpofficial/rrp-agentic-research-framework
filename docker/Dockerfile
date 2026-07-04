FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
      pandoc \
      ca-certificates \
      libxml2-dev \
      libxslt1-dev \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /uvx /usr/local/bin/

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-cache --no-dev --no-install-project

COPY src ./src
RUN uv sync --frozen --no-cache --no-dev

RUN useradd -m -u 1000 -s /usr/sbin/nologin researcher \
    && mkdir -p /output /corpus /logs /data/blocklist \
    && chown -R researcher:researcher /app /output /logs

USER researcher
ENV PATH="/app/.venv/bin:$PATH"
ENV RA_OUTPUT_DIR=/output
ENV RA_CORPUS_DIR=""
ENV RA_LOGS_DIR=/logs
ENV RA_BLOCKLIST_DIR=/data/blocklist

LABEL org=rrp-agentic-research-framework

# Invoke the already-synced venv's console script directly rather than
# `uv run` -- uv run would try to write its own cache dir at container
# startup, which fails under --read-only (there is nothing left for uv to
# resolve/sync at runtime anyway; uv sync already fully populated .venv
# during the build).
ENTRYPOINT ["rrp-agentic-research-framework"]
