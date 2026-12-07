# Built from the repository root (see compose.yml) so the poker engine can be included.

FROM rust:1-slim@sha256:391b75c3f92c9be38199a8c5b93a4e05394f1b33e288aac99f327706f918a578 AS engine
WORKDIR /src
COPY engines/poker ./
RUN cargo build --release --locked

FROM python:3.15-slim@sha256:08a4c22c92b79ec821a7ad49768480039ee5b7accac3955228e75366e30abc8e

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv

# Exactly the versions in uv.lock, which CI tested, never whatever is newest on PyPI: on
# 2026-12-04 a new opentelemetry-api release broke FastAPI and took the hub down (docs/incidents.md).
COPY --from=ghcr.io/astral-sh/uv:0.11@sha256:77280f2f771df71f90786c314fe1bbc1e023feac652969bbf139c280babf2eb7 /uv /usr/local/bin/uv
COPY api/pyproject.toml api/uv.lock ./
RUN uv export --frozen --no-dev --no-emit-project -o /tmp/requirements.txt \
    && pip install --no-cache-dir --require-hashes -r /tmp/requirements.txt
COPY api/app ./app
COPY api/content ./content
# Copied into the owner's My files/Project on start (app/modules/files/project_docs.py).
COPY README.md MILESTONES.md docs/ ./project-docs/
RUN pip install --no-cache-dir --no-deps .
COPY --from=engine /src/target/release/poker-engine /usr/local/bin/poker-engine

COPY api/docker-entrypoint.py /usr/local/bin/docker-entrypoint.py
# Starts as root only to fix ownership of the mounted data folders, then runs as "hub".
RUN useradd --system --uid 1000 hub && mkdir -p /srv/data /srv/files && chown hub /srv/data /srv/files

EXPOSE 8000
# Only Caddy can reach the API (compose.yml doesn't publish it), so trust the client address
# Caddy forwards: the API lets in devices on the home network without a login.
ENTRYPOINT ["python", "/usr/local/bin/docker-entrypoint.py"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
