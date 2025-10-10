FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

ARG INSTALL_DEV=false
COPY requirements-dev.txt /app/requirements-dev.txt
RUN if [ "$INSTALL_DEV" = "true" ]; then \
      pip install --no-cache-dir -r /app/requirements-dev.txt ; \
    fi

COPY api /app/api
COPY etl /app/etl
COPY tests /app/tests

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

RUN printf '#!/bin/sh\nexec pytest -q \"$@\"\n' > /usr/local/bin/run-tests && \
    chmod +x /usr/local/bin/run-tests

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
