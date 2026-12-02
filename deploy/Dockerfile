FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    ENGRAM_EMBED=hash \
    ENGRAM_HOME=/app

COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install .

# The image ships the example vault, never a personal one.
COPY examples/vault ./vault

EXPOSE 8080

# The index is derived, so rebuilding it at boot is the whole persistence story.
CMD ["sh", "-c", "engram ingest --reset && engram serve --host 0.0.0.0 --port ${PORT:-8080}"]
