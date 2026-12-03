# syntax=docker/dockerfile:1.7

FROM node:22-bookworm-slim@sha256:be979e5523c76fa4d5ca4ebd3099078f220aa47ec39c48ad5b5df9314debd6eb AS client
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENGRAM_HOME=/app

WORKDIR /app

RUN groupadd --system engram \
    && useradd --system --gid engram --home /app --shell /usr/sbin/nologin engram

COPY pyproject.toml README.md ./
COPY src ./src
COPY --from=client /src/engram/interfaces/web/dist ./src/engram/interfaces/web/dist
RUN pip install .

# The image ships the example vault, never a personal one.
COPY examples/vault ./vault
RUN chown -R engram:engram /app

USER engram

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.getenv('PORT','8080') + '/healthz', timeout=3)"

CMD ["sh", "-c", "engram ingest --reset && engram serve --host 0.0.0.0 --port ${PORT:-8080}"]
