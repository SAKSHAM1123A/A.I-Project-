from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class PredictionStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        database_uri = f"file:{self.db_path.resolve().as_posix()}?mode=rwc"
        connection = sqlite3.connect(database_uri, uri=True)
        connection.row_factory = sqlite3.Row
        # OneDrive-backed folders can be flaky with SQLite journals, so we keep
        # the journal in memory for this local app.
        connection.execute("PRAGMA journal_mode=MEMORY")
        connection.execute("PRAGMA synchronous=OFF")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS predictions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    input_json TEXT NOT NULL,
                    prediction_value REAL NOT NULL,
                    unit TEXT NOT NULL
                )
                """
            )

    def save_prediction(
        self,
        mode: str,
        summary: str,
        inputs: dict[str, Any],
        prediction_value: float,
        unit: str,
    ) -> dict[str, Any]:
        created_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT INTO predictions (created_at, mode, summary, input_json, prediction_value, unit)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    mode,
                    summary,
                    json.dumps(inputs),
                    float(prediction_value),
                    unit,
                ),
            )
            prediction_id = cursor.lastrowid
        return {"id": prediction_id, "created_at": created_at}

    def list_predictions(self, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(limit, 100))
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, created_at, mode, summary, input_json, prediction_value, unit
                FROM predictions
                ORDER BY id DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()

        return [
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "mode": row["mode"],
                "summary": row["summary"],
                "inputs": json.loads(row["input_json"]),
                "prediction": round(float(row["prediction_value"]), 2),
                "unit": row["unit"],
            }
            for row in rows
        ]
