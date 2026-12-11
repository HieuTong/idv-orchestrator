import sqlite3
import time

conn = sqlite3.connect("idv.db", check_same_thread=False)
conn.row_factory = sqlite3.Row
conn.execute(
    """
    CREATE TABLE IF NOT EXISTS journeys (
        journey_id TEXT PRIMARY KEY,
        status TEXT NOT NULL,
        provider TEXT NOT NULL,
        verified INTEGER NOT NULL,
        attempts INTEGER NOT NULL,
        duration_ms REAL NOT NULL,
        total_ms REAL NOT NULL,
        created_at REAL NOT NULL
    )
    """
)
conn.commit()


def get_journey(journey_id):
    row = conn.execute(
        "SELECT * FROM journeys WHERE journey_id = ?", (journey_id,)
    ).fetchone()
    return dict(row) if row else None


def save_journey(result):
    status = "VERIFIED" if result["verified"] else "REJECTED"
    conn.execute(
        "INSERT OR IGNORE INTO journeys VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            result["journey_id"],
            status,
            result["provider"],
            int(result["verified"]),
            result["attempts"],
            result["duration_ms"],
            result["total_ms"],
            time.time(),
        ),
    )
    conn.commit()


def percentile(sorted_values, p):
    index = round((p / 100) * (len(sorted_values) - 1))
    return sorted_values[index]


def metrics():
    rows = conn.execute(
        "SELECT provider, verified, total_ms FROM journeys"
    ).fetchall()
    out = {}
    for provider in sorted({r["provider"] for r in rows}):
        mine = [r for r in rows if r["provider"] == provider]
        durations = sorted(r["total_ms"] for r in mine)
        out[provider] = {
            "count": len(mine),
            "pass_rate": round(sum(r["verified"] for r in mine) / len(mine), 3),
            "p50_ms": percentile(durations, 50),
            "p95_ms": percentile(durations, 95),
        }
    return out
