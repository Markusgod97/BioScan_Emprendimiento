# BioScan — imagen única para el dashboard (Streamlit) y la API (FastAPI).
#
#   docker build -t bioscan .
#   docker run -p 8501:8501 -v bioscan-data:/data --env-file .env bioscan                  # dashboard
#   docker run -p 8000:8000 -v bioscan-data:/data --env-file .env bioscan \
#       uvicorn bioscan.api:app --host 0.0.0.0 --port 8000                                  # API
#
# Los datos del piloto (SQLite + imágenes de resultado) viven en /data: móntalo en un volumen
# persistente o se perderán al recrear el contenedor.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    BIOSCAN_DB=/data/bioscan.db \
    BIOSCAN_RESULTADOS=/data/resultados

RUN useradd --create-home --uid 1000 bioscan \
    && mkdir -p /data \
    && chown bioscan:bioscan /data

WORKDIR /app
COPY requirements.txt requirements.lock.txt ./
RUN pip install -r requirements.lock.txt

COPY --chown=bioscan:bioscan . .
USER bioscan

VOLUME ["/data"]
EXPOSE 8501 8000

# Streamlit expone su estado en /_stcore/health. PORT permite que plataformas como Render o Fly
# asignen el puerto; por defecto 8501.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import os,urllib.request; urllib.request.urlopen('http://localhost:%s/_stcore/health' % os.environ.get('PORT', '8501'), timeout=4)" || exit 1

CMD ["sh", "-c", "streamlit run app.py --server.port=${PORT:-8501} --server.address=0.0.0.0"]
