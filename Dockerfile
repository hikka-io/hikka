FROM python:3.13.1-alpine3.20 as base

ENV VIRTUAL_ENV=/project/.venv \
    PATH="/project/.venv/bin:$PATH"


FROM base as builder

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /usr/local/bin/uv

ENV UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN apk add gcc python3-dev musl-dev linux-headers

WORKDIR /project

COPY pyproject.toml uv.lock ./

RUN uv sync --locked --no-dev



FROM base as runtime

COPY --from=builder ${VIRTUAL_ENV} ${VIRTUAL_ENV}

WORKDIR /project

# app source files
COPY sync.py .
COPY aggregator.py .
COPY app ./app

# db migrations files
COPY alembic ./alembic
COPY docs/alembic.example.ini ./alembic.ini

CMD uvicorn --factory app:create_app --host 0.0.0.0 --port 8000
