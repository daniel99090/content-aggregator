FROM python:3.15.3-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

FROM base AS tests
RUN pip install --no-cache-dir '.[test]'
COPY tests ./tests
CMD ["python", "-m", "pytest"]

FROM base AS runtime
RUN groupadd --system reader && useradd --system --gid reader reader && mkdir -p /app/instance && chown reader:reader /app/instance
USER reader
EXPOSE 8000
CMD ["python", "-m", "readdesk", "serve", "--initialize", "--host", "0.0.0.0", "--port", "8000"]
