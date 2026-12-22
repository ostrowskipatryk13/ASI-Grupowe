import argparse

import httpx

from asi_project.api.schemas import PredictionRequest, PredictionResponse
from asi_project.api.settings import Settings

payload = {
    "Call Failure": 2,
    "Complains": 0,
    "Subscription Length": 30,
    "Charge Amount": 2,
    "Seconds of Use": 4800,
    "Frequency of use": 90,
    "Frequency of SMS": 55,
    "Distinct Called Numbers": 20,
    "Age Group": 3,
    "Tariff Plan": 1,
    "Status": 1,
    "Age": 30,
}


def predict(client, settings, version):
    headers = {"X-API-Key": settings.api_key.get_secret_value()}

    response = client.post("/predict", json=payload, headers=headers)
    response.raise_for_status()

    result = PredictionResponse.model_validate(response.json(), strict=True)

    if result.model_version != version:
        raise RuntimeError("Niezgodne wersje modelu")

    return result


def check_sql(client, settings, version):
    from sqlalchemy import create_engine, func, select

    from asi_project.api.repository import predictions

    if not settings.database_url:
        raise RuntimeError("Brak DATABASE_URL")

    engine = create_engine(settings.database_url)

    try:
        with engine.connect() as conn:
            last_id = conn.scalar(select(func.max(predictions.c.id))) or 0

        result = predict(client, settings, version)

        query = select(predictions).where(
            predictions.c.id > last_id,
            predictions.c.model_version == version,
            predictions.c.label == result.label,
            predictions.c.probability == result.probability,
        )

        with engine.connect() as conn:
            rows = conn.execute(query).mappings()

            if not any(row["payload"] == payload for row in rows):
                raise RuntimeError("Brak nowej predykcji w bazie")

        return result

    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8002")
    args = parser.parse_args()

    settings = Settings()

    PredictionRequest.model_validate(payload)

    with httpx.Client(base_url=args.url, timeout=60) as client:
        health = client.get("/healthz").raise_for_status().json()

        if health["status"] != "ok" or health["persistence"] != settings.persistence:
            raise RuntimeError(f"Nieoczekiwany stan API: {health}")

        version = health["model_version"]

        if settings.persistence == "sql":
            result = check_sql(client, settings, version)
        else:
            result = predict(client, settings, version)

    print("SMOKE OK", settings.persistence, result.model_dump_json())


if __name__ == "__main__":
    main()
