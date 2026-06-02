"""SQLite storage for divination records and ratings."""

from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path

CN_TZ = timezone(timedelta(hours=8))

SCHEMA = """
CREATE TABLE IF NOT EXISTS records (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ts          TEXT,
  question    TEXT,
  category    TEXT,
  ben_gua     TEXT,
  zhi_gua     TEXT,
  n_changing  INTEGER,
  rating      INTEGER
);
"""


def init_db(db_path: str | Path) -> None:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.execute(SCHEMA)
        conn.commit()


def insert_record(
    db_path: str | Path,
    *,
    question: str,
    category: str,
    ben_gua: str,
    zhi_gua: str | None,
    n_changing: int,
) -> int:
    ts = datetime.now(CN_TZ).isoformat(timespec="seconds")
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO records (ts, question, category, ben_gua, zhi_gua, n_changing, rating)
            VALUES (?, ?, ?, ?, ?, ?, NULL)
            """,
            (ts, question, category, ben_gua, zhi_gua or "", n_changing),
        )
        conn.commit()
        return int(cursor.lastrowid)


def update_rating(db_path: str | Path, record_id: int, rating: int) -> bool:
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(
            "UPDATE records SET rating = ? WHERE id = ?",
            (rating, record_id),
        )
        conn.commit()
        return cursor.rowcount > 0


def export_csv_text(db_path: str | Path) -> str:
    init_db(db_path)
    output = StringIO()
    writer = csv.writer(output)
    fields = ["ts", "question", "category", "ben_gua", "zhi_gua", "n_changing", "rating"]
    writer.writerow(fields)

    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT ts, question, category, ben_gua, zhi_gua, n_changing, rating
            FROM records
            ORDER BY id ASC
            """
        ).fetchall()
    for row in rows:
        writer.writerow([row[field] for field in fields])

    return output.getvalue()

