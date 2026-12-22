# Obraz API (Sprint 4): FastAPI + model produkcyjny. Bez Condy i bez sekretów.
# Budowanie (z katalogu głównego repo):  docker build -f docker/api.Dockerfile -t asi-api .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000 \
    MODEL_DIR=/app/model

# LightGBM (backend modelu AutoGluona) potrzebuje biblioteki OpenMP.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 1. Zależności — osobna warstwa, żeby zmiana kodu nie instalowała wszystkiego od nowa.
COPY constraints.txt ./
COPY requirements/api.txt requirements/model-runtime.txt requirements/
RUN pip install -c constraints.txt -r requirements/api.txt -r requirements/model-runtime.txt

# 2. Kod projektu (pakiet asi_project).
COPY pyproject.toml README.md ./
COPY src/ src/
RUN pip install --no-deps .

# 3. Model produkcyjny: pakiet pobrany z W&B (alias production) przez scripts/smoke_model.py.
COPY data/06_models/smoke/ /app/model/

# 4. Użytkownik bez uprawnień roota; /data to miejsce na wolumen z bazą SQLite.
RUN useradd --create-home appuser \
    && mkdir /data \
    && chown appuser /data
USER appuser

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn asi_project.api.main:app --host 0.0.0.0 --port ${PORT}"]
