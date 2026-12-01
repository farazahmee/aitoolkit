FROM python:3.12-slim

WORKDIR /app

# System deps: none required beyond what's in the slim base image.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV PORT=8000
EXPOSE 8000

# Basic container-level liveness signal, in addition to the ALB/ECS target group health
# check that should also be pointed at GET /health.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,os,sys; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",8000)}/health', timeout=3).status == 200 else 1)"

# gunicorn managing uvicorn workers: each request is I/O-bound (Gemini calls run in a
# thread pool / async), so a small worker count with the async event loop handles
# concurrency well. Tune WEB_CONCURRENCY via an ECS task env var if needed; scale further
# by running more ECS tasks rather than piling on workers per container.
ENV WEB_CONCURRENCY=2
CMD ["sh", "-c", "gunicorn app.main:app -k uvicorn.workers.UvicornWorker -w ${WEB_CONCURRENCY} -b 0.0.0.0:${PORT} --timeout 120"]
