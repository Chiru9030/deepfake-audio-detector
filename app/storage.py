from __future__ import annotations

import json
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any


class AudioForensicsStore:
    """SQLite WAL archive for acoustic spectral features, deepfake verdicts, and chain-of-custody logs."""

    def __init__(self, data_dir: str) -> None:
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self.db_path = os.path.join(data_dir, "audio_forensics.db")
        self._lock = Lock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.executescript(
                """
                PRAGMA journal_mode=WAL;
                PRAGMA synchronous=NORMAL;
                PRAGMA foreign_keys=ON;
                PRAGMA busy_timeout=5000;

                CREATE TABLE IF NOT EXISTS audio_analyses (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    sha256_digest TEXT NOT NULL,
                    sample_rate INTEGER NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    verdict TEXT NOT NULL,
                    deepfake_probability REAL NOT NULL,
                    features_json TEXT NOT NULL,
                    spectrum_bins_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_audio_created ON audio_analyses(created_at DESC);

                CREATE TABLE IF NOT EXISTS forensics_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                """
            )
            self._conn.commit()

    def ping(self) -> None:
        with self._lock:
            self._conn.execute("SELECT 1").fetchone()

    def save_analysis(self, entry: dict[str, Any]) -> dict[str, Any]:
        rec_id = "aud-" + secrets.token_hex(6)
        now = datetime.now(timezone.utc).isoformat()
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO audio_analyses (
                    id, filename, sha256_digest, sample_rate, duration_ms,
                    verdict, deepfake_probability, features_json, spectrum_bins_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec_id,
                    entry["filename"],
                    entry["sha256_digest"],
                    int(entry["sample_rate"]),
                    int(entry["duration_ms"]),
                    entry["verdict"],
                    float(entry["deepfake_probability"]),
                    json.dumps(entry["features"]),
                    json.dumps(entry["spectrum_bins"]),
                    now,
                ),
            )
            self._conn.commit()
        return {**entry, "id": rec_id, "created_at": now}

    def list_analyses(self, limit: int = 30) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT id, filename, sha256_digest, sample_rate, duration_ms,
                       verdict, deepfake_probability, features_json, spectrum_bins_json, created_at
                FROM audio_analyses ORDER BY created_at DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["features"] = json.loads(d.pop("features_json"))
                d["spectrum_bins"] = json.loads(d.pop("spectrum_bins_json"))
                out.append(d)
            return out

    def record_event(self, actor: str, action: str, detail: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO forensics_events (actor, action, detail, created_at) VALUES (?, ?, ?, ?)",
                (actor, action, detail, datetime.now(timezone.utc).isoformat()),
            )
            self._conn.commit()

    def list_events(self, limit: int = 25) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT id, actor, action, detail, created_at FROM forensics_events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()
