FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY packages/core ./packages/core
RUN pip install --no-cache-dir . \
    && useradd --create-home --uid 10001 devpilot \
    && mkdir -p /data \
    && chown -R 10001:10001 /app /data
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "devpilot.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
