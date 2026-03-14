# ---------- builder ----------
FROM python:3.14.3-slim AS builder

WORKDIR /app
COPY . .

RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

RUN uv sync --frozen --no-dev

# ---------- runtime ----------
FROM python:3.14.3-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /app /app
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

CMD ["uv", "run", "python", "-m", "app.gui"]
