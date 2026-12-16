FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RKF_DB_PATH=/data/recognition.sqlite3
WORKDIR /app
COPY applications/recognition_ops/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt \
    && groupadd --gid 10001 recognition \
    && useradd --uid 10001 --gid 10001 --no-create-home recognition \
    && mkdir /data \
    && chown recognition:recognition /data
COPY applications/__init__.py /app/applications/__init__.py
COPY applications/recognition_ops /app/applications/recognition_ops
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/readyz', timeout=3).read()"
CMD ["python", "-m", "applications.recognition_ops", "serve", "--host", "0.0.0.0", "--port", "8080"]
