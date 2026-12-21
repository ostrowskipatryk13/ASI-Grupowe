import json

import pytest

pytest.importorskip("fastapi", reason="Zainstaluj: pip install -r requirements/api.txt")
sa = pytest.importorskip("sqlalchemy")


def test_healthz_without_token(make_client):
    client, _ = make_client("disabled")
    with client:
        response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "model_version": "fake-abcdef1",
        "persistence": "disabled",
    }


def test_predict_valid_request(make_client, fake_model, valid_row, headers, features):
    client, _ = make_client("disabled")
    with client:
        response = client.post("/predict", json=valid_row, headers=headers)
    assert response.status_code == 200
    assert response.json() == {"label": 1, "probability": 0.8, "model_version": "fake-abcdef1"}
    assert fake_model.seen_columns == features  # do modelu trafiają tylko cechy z metadata


def test_predict_missing_field_returns_422(make_client, valid_row, headers):
    client, _ = make_client("disabled")
    row = {key: value for key, value in valid_row.items() if key != "Age"}
    with client:
        response = client.post("/predict", json=row, headers=headers)
    assert response.status_code == 422


def test_predict_wrong_type_returns_422(make_client, valid_row, headers):
    client, _ = make_client("disabled")
    with client:
        response = client.post(
            "/predict", json={**valid_row, "Age": "trzydzieści"}, headers=headers
        )
    assert response.status_code == 422


def test_predict_excluded_feature_returns_422(make_client, valid_row, headers):
    client, _ = make_client("disabled")
    with client:
        response = client.post(
            "/predict", json={**valid_row, "Customer Value": 197.6}, headers=headers
        )
    assert response.status_code == 422


def test_predict_without_token_returns_401(make_client, valid_row):
    client, _ = make_client("disabled")
    with client:
        response = client.post("/predict", json=valid_row)
    assert response.status_code == 401


def test_predict_wrong_token_returns_401(make_client, valid_row):
    client, _ = make_client("disabled")
    with client:
        response = client.post("/predict", json=valid_row, headers={"X-API-Key": "zly-token"})
    assert response.status_code == 401


def test_sql_mode_saves_prediction(make_client, valid_row, headers):
    client, db_path = make_client("sql")
    with client:
        response = client.post("/predict", json=valid_row, headers=headers)
    assert response.status_code == 200

    engine = sa.create_engine(f"sqlite:///{db_path.as_posix()}")
    with engine.connect() as connection:
        rows = connection.execute(sa.text("SELECT payload, label, model_version FROM predictions"))
        rows = rows.fetchall()
    engine.dispose()
    assert len(rows) == 1
    payload, label, model_version = rows[0]
    assert json.loads(payload) == valid_row
    assert label == 1
    assert model_version == "fake-abcdef1"


def test_disabled_mode_does_not_create_database(make_client, valid_row, headers):
    client, db_path = make_client("disabled")
    with client:
        response = client.post("/predict", json=valid_row, headers=headers)
    assert response.status_code == 200
    assert not db_path.exists()


def test_rejected_request_is_not_saved(make_client, valid_row):
    client, db_path = make_client("sql")
    with client:
        client.post("/predict", json=valid_row)  # brak tokenu
    engine = sa.create_engine(f"sqlite:///{db_path.as_posix()}")
    with engine.connect() as connection:
        count = connection.execute(sa.text("SELECT COUNT(*) FROM predictions")).scalar()
    engine.dispose()
    assert count == 0


def test_prediction_writes_one_json_log_line_without_secret(
    make_client, capsys, valid_row, headers
):
    client, _ = make_client("disabled")
    with client:
        capsys.readouterr()  # pomiń log startu
        client.post("/predict", json=valid_row, headers=headers)
    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    records = [json.loads(line) for line in lines]
    predictions = [record for record in records if record["event"] == "prediction"]
    assert len(predictions) == 1
    assert predictions[0]["label"] == 1
    assert predictions[0]["model_version"] == "fake-abcdef1"
    assert headers["X-API-Key"] not in "\n".join(lines)
