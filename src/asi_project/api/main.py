import secrets
import time
from contextlib import asynccontextmanager
from typing import Annotated

import pandas as pd
from fastapi import FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from sqlalchemy.exc import SQLAlchemyError

from asi_project.api.logs import log_event
from asi_project.api.repository import PredictionRepository
from asi_project.api.schemas import PredictionRequest, PredictionResponse
from asi_project.api.settings import Settings
from asi_project.data import normalize_input
from asi_project.model_package import load_model_package

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = Settings()

    model, metadata = load_model_package(settings.model_dir)

    app.state.settings = settings
    app.state.model = model
    app.state.metadata = metadata
    app.state.model_version = f"{metadata['model_name']}-{metadata['git_sha'][:7]}"

    app.state.repository = PredictionRepository(settings)

    log_event(
        "startup",
        model_version=app.state.model_version,
        persistence=settings.persistence,
    )
    try:
        yield
    finally:
        app.state.repository.close()


app = FastAPI(title="Iranian Churn API", lifespan=lifespan)


@app.get("/healthz")
def healthz():
    return {
        "status": "ok",
        "model_version": app.state.model_version,
        "persistence": app.state.settings.persistence,
    }


@app.post("/predict", response_model=PredictionResponse)
def predict(
    request: PredictionRequest,
    api_key: Annotated[str | None, Security(api_key_header)],
):
    start = time.perf_counter()
    expected_key = app.state.settings.api_key.get_secret_value()

    if not api_key or not secrets.compare_digest(api_key.encode(), expected_key.encode()):
        raise HTTPException(
            status_code=401,
            detail="Nieprawidłowy lub brakujący klucz API",
        )

    payload = request.model_dump(by_alias=True)

    df = pd.DataFrame([payload])

    df = normalize_input(df)

    model = app.state.model
    metadata = app.state.metadata

    X = df[metadata["features"]]

    prediction = model.predict(X)
    probabilities = model.predict_proba(X)

    label = int(prediction.iloc[0])
    probability = float(probabilities[1].iloc[0])

    result = PredictionResponse(
        label=label,
        probability=probability,
        model_version=app.state.model_version,
    )

    try:
        app.state.repository.save(payload, result)
    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Nie udało się zapisać predykcji",
        ) from None

    log_event(
        "prediction",
        model_version=result.model_version,
        label=result.label,
        probability=round(result.probability, 6),
        persistence=app.state.settings.persistence,
        latency_ms=round((time.perf_counter() - start) * 1000, 2),
    )
    return result
