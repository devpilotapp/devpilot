FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==8.3.5
RUN useradd --create-home --uid 65532 runner
USER 65532:65532
WORKDIR /workspace
