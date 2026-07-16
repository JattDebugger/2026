FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Install dependencies first (cached layer)
COPY pyproject.toml README.md ./
COPY exchange orderbook matching execution marketdata risk analytics \
     dashboard replay api websocket strategies config cli ./

RUN uv sync --extra dev

# Copy application source
COPY . .

EXPOSE 8000 8050

CMD ["uv", "run", "quantx", "dashboard"]
