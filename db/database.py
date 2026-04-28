import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "rides.db"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        existing = {row[1] for row in conn.execute("PRAGMA table_info(messages)")}
        if existing:
            # Drop and recreate if schema is missing required columns
            required = {"date_posted", "source", "confidence"}
            if not required.issubset(existing):
                conn.execute("DROP TABLE messages")
                existing = set()
        if not existing:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS messages (
                    id              INTEGER PRIMARY KEY AUTOINCREMENT,
                    date_posted     TEXT,
                    time_posted     TEXT,
                    sender          TEXT NOT NULL,
                    message         TEXT NOT NULL,
                    departure_time  TEXT,
                    pickup_zone     TEXT,
                    destination     TEXT,
                    direction       TEXT,
                    available_seats INTEGER,
                    confidence      REAL    DEFAULT 0.5,
                    source          TEXT NOT NULL DEFAULT 'whatsapp'
                )
                """
            )
        else:
            for col, ddl in [
                ("source",     "ALTER TABLE messages ADD COLUMN source TEXT NOT NULL DEFAULT 'whatsapp'"),
                ("confidence", "ALTER TABLE messages ADD COLUMN confidence REAL DEFAULT 0.5"),
            ]:
                if col not in existing:
                    conn.execute(ddl)


def insert_messages(messages: list[dict], source: str = "whatsapp") -> int:
    if not messages:
        return 0
    rows = [{**m, "source": source} for m in messages]
    with _connect() as conn:
        conn.executemany(
            """
            INSERT INTO messages
                (date_posted, time_posted, sender, message, departure_time,
                 pickup_zone, destination, direction, available_seats, confidence, source)
            VALUES
                (:date_posted, :time_posted, :sender, :message, :departure_time,
                 :pickup_zone, :destination, :direction, :available_seats,
                 :confidence, :source)
            """,
            rows,
        )
    return len(rows)


def insert_manual_ride(ride: dict) -> int:
    row = {**ride, "source": "manual", "confidence": ride.get("confidence", 1.0)}
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO messages
                (date_posted, time_posted, sender, message, departure_time,
                 pickup_zone, destination, direction, available_seats, confidence, source)
            VALUES
                (:date_posted, :time_posted, :sender, :message, :departure_time,
                 :pickup_zone, :destination, :direction, :available_seats,
                 :confidence, :source)
            """,
            row,
        )
    return 1


def get_all_messages() -> list[dict]:
    with _connect() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM messages").fetchall()]


def get_all_rides() -> list[dict]:
    """All rides from both WhatsApp uploads and manual entries."""
    return get_all_messages()


def get_recent_messages(days: int = 3) -> list[dict]:
    """Returns recent rides from both WhatsApp uploads and manual entries.
    Anchors on the latest date across all sources so manual entries always appear."""
    with _connect() as conn:
        row = conn.execute("SELECT MAX(date_posted) FROM messages").fetchone()
        if not row or not row[0]:
            return []
        latest = datetime.fromisoformat(row[0]).date()
        cutoff = (latest - timedelta(days=days)).isoformat()
        rows = conn.execute(
            """SELECT * FROM messages
               WHERE date_posted >= ?
               ORDER BY date_posted DESC, time_posted DESC
               LIMIT 50""",
            (cutoff,),
        ).fetchall()
        return [dict(r) for r in rows]


def clear_messages() -> None:
    """Remove only WhatsApp-sourced messages; manual entries are preserved."""
    with _connect() as conn:
        conn.execute("DELETE FROM messages WHERE source = 'whatsapp'")


def message_count() -> int:
    with _connect() as conn:
        return conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
