FROM public.ecr.aws/docker/library/python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH

WORKDIR /app

# Install uv
RUN pip install --no-cache-dir uv

# Install production dependencies only, with bytecode compiled at build time for fast startup.
# The venv lives outside /app so a source bind mount cannot hide it.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache

# Copy source
COPY . .
RUN python -m compileall -q app && chmod +x entrypoint.sh

EXPOSE 8000

CMD ["/app/entrypoint.sh"]
