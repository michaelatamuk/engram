FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENGRAM_EMBED=hash \
    ENGRAM_VAULT=/app/vault \
    ENGRAM_DB=/app/data/index.db

COPY pyproject.toml README.md ./
COPY engram ./engram
RUN pip install .

COPY vault ./vault

EXPOSE 8080

# The index is derived, so rebuilding it at boot is the whole persistence story.
CMD ["sh", "-c", "engram ingest --reset && engram serve --host 0.0.0.0 --port ${PORT:-8080}"]
