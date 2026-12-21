from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
)

from asi_project.api.schemas import PredictionResponse
from asi_project.api.settings import Settings

metadata = MetaData()

predictions = Table(
    "predictions",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("timestamp", DateTime(timezone=True), nullable=False),
    Column("payload", JSON, nullable=False),
    Column("label", Integer, nullable=False),
    Column("probability", Float, nullable=False),
    Column("model_version", String, nullable=False),
)


class PredictionRepository:
    def __init__(self, settings: Settings):
        self.engine = None

        if settings.persistence == "sql":
            if not settings.database_url:
                raise ValueError("DATABASE_URL jest wymagany w trybie sql")

            self.engine = create_engine(
                settings.database_url,
                hide_parameters=True,
            )

            metadata.create_all(self.engine)

    def save(self, payload: dict, result: PredictionResponse) -> None:
        if self.engine is None:
            return

        with self.engine.begin() as connection:
            connection.execute(
                predictions.insert().values(
                    timestamp=datetime.now(UTC),
                    payload=payload,
                    label=result.label,
                    probability=result.probability,
                    model_version=result.model_version,
                )
            )

    def close(self) -> None:
        if self.engine is not None:
            self.engine.dispose()
