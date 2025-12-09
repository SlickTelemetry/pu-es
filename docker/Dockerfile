FROM python:3.14.2-slim

WORKDIR /app
COPY . .

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
RUN uv sync --frozen --no-dev
RUN apt-get update && apt-get install -y curl

CMD ["uv", "run", "python", "-m", "app.gui"]
