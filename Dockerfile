FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY _build_backend.py pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs
RUN pip install --no-cache-dir .
RUN useradd --create-home --uid 10001 tracecrumb && mkdir -p /app/var && chown -R tracecrumb:tracecrumb /app
USER tracecrumb
ENTRYPOINT ["tracecrumb-acquire"]
CMD ["--root", "/app", "doctor"]
