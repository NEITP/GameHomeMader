FROM python:3.15-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_HOST=0.0.0.0 \
    FLASK_PORT=5000 \
    FLASK_DEBUG=false

COPY requirements-server.txt ./
RUN pip install --no-cache-dir -r requirements-server.txt \
    && useradd --create-home --shell /usr/sbin/nologin gamestraders

COPY --chown=gamestraders:gamestraders server ./server
COPY --chown=gamestraders:gamestraders database ./database

USER gamestraders

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/health', timeout=3)"

CMD ["python", "-m", "server.app"]
