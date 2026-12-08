FROM python:3.11-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# DGX Spark is ARM64; pyswisseph builds its C extension from source on this platform.
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential fonts-noto-core ghostscript pngquant poppler-utils qpdf libqpdf-dev tesseract-ocr tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
RUN pip install --no-cache-dir .
COPY app ./app
COPY tests ./tests
COPY alembic.ini ./
COPY migrations ./migrations
COPY docker-entrypoint.sh /usr/local/bin/advance-astro-api
RUN chmod 755 /usr/local/bin/advance-astro-api
EXPOSE 8000
ENTRYPOINT ["/usr/local/bin/advance-astro-api"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

