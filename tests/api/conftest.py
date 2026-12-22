"""Fixture'y testów API: sztuczny model i tymczasowa baza zamiast prawdziwych."""

import pandas as pd
import pytest

API_KEY = "test-key"
FEATURES = [
    "Call Failure",
    "Subscription Length",
    "Seconds of Use",
    "Frequency of use",
    "Frequency of SMS",
    "Distinct Called Numbers",
    "Age",
    "Complains",
    "Charge Amount",
    "Age Group",
    "Tariff Plan",
    "Status",
]
VALID_ROW = {
    "Call Failure": 8,
    "Complains": 0,
    "Subscription Length": 38,
    "Charge Amount": 0,
    "Seconds of Use": 4370,
    "Frequency of use": 71,
    "Frequency of SMS": 5,
    "Distinct Called Numbers": 17,
    "Age Group": 3,
    "Tariff Plan": 1,
    "Status": 1,
    "Age": 30,
}


class FakeModel:
    def __init__(self):
        self.seen_columns = None

    def predict(self, X: pd.DataFrame) -> pd.Series:
        self.seen_columns = list(X.columns)
        return pd.Series([1] * len(X))

    def predict_proba(self, X: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({0: [0.2] * len(X), 1: [0.8] * len(X)})


@pytest.fixture
def fake_model():
    return FakeModel()


@pytest.fixture
def make_client(tmp_path, monkeypatch, fake_model):
    from fastapi.testclient import TestClient

    from asi_project.api import main

    def _make(persistence: str):
        db_path = tmp_path / "predictions.sqlite"
        monkeypatch.setenv("MODEL_DIR", str(tmp_path / "model"))
        monkeypatch.setenv("PERSISTENCE", persistence)
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path.as_posix()}")
        monkeypatch.setenv("API_KEY", API_KEY)
        metadata = {"model_name": "fake", "git_sha": "abcdef1234567", "features": FEATURES}
        monkeypatch.setattr(main, "load_model_package", lambda _: (fake_model, metadata))
        return TestClient(main.app), db_path

    return _make


@pytest.fixture
def valid_row() -> dict:
    return dict(VALID_ROW)


@pytest.fixture
def headers() -> dict:
    return {"X-API-Key": API_KEY}


@pytest.fixture
def features() -> list[str]:
    return list(FEATURES)
