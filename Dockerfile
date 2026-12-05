FROM python:3.11.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/src

WORKDIR /app

COPY pyproject.toml ./
COPY src/ ./src/
COPY tests/ ./tests/

RUN pip install --upgrade pip==24.3.1 && \
    pip install ".[dev]"

CMD ["sh", "-c", "pytest -v && python -m src.main --calls 100000 --concurrency 256"]