"""Async SQLite storage for positions and raw RSSI samples."""
from __future__ import annotations

import json
from pathlib import Path

import aiosqlite

import config
from backend.models import Position, RSSIMeasurement


class Database:
    def __init__(self, path: Path = config.DATABASE_PATH):
        self.path = Path(path)
        self._db: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        config.ensure_dirs()
        self._db = await aiosqlite.connect(self.path)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("PRAGMA journal_mode=WAL")
        await self._db.execute("PRAGMA synchronous=NORMAL")
        await self._db.execute("""
            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_mac TEXT NOT NULL,
                ts REAL NOT NULL,
                x REAL NOT NULL,
                y REAL NOT NULL,
                confidence REAL NOT NULL,
                method TEXT NOT NULL,
                readings_json TEXT NOT NULL
            )
        """)
        await self._db.execute("""
            CREATE TABLE IF NOT EXISTS rssi_samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                client_mac TEXT NOT NULL,
                ap_mac TEXT NOT NULL,
                rssi REAL NOT NULL,
                ts REAL NOT NULL,
                channel INTEGER,
                ssid TEXT,
                raw_json TEXT
            )
        """)
        await self._db.execute("CREATE INDEX IF NOT EXISTS idx_positions_client_ts ON positions(client_mac, ts)")
        await self._db.execute("CREATE INDEX IF NOT EXISTS idx_samples_client_ts ON rssi_samples(client_mac, ts)")
        await self._db.commit()

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None

    @property
    def db(self) -> aiosqlite.Connection:
        if self._db is None:
            raise RuntimeError("Database is not connected")
        return self._db

    async def save_position(self, position: Position) -> None:
        readings_json = json.dumps([r.model_dump() for r in position.readings], ensure_ascii=False)
        await self.db.execute(
            """
            INSERT INTO positions(client_mac, ts, x, y, confidence, method, readings_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (position.client_mac, position.ts, position.x, position.y, position.confidence, position.method, readings_json),
        )
        await self.db.commit()

    async def save_sample(self, sample: RSSIMeasurement) -> None:
        await self.db.execute(
            """
            INSERT INTO rssi_samples(client_mac, ap_mac, rssi, ts, channel, ssid, raw_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sample.client_mac,
                sample.ap_mac,
                sample.rssi,
                sample.ts,
                sample.channel,
                sample.ssid,
                json.dumps(sample.raw, ensure_ascii=False) if sample.raw else None,
            ),
        )
        await self.db.commit()

    async def get_track(self, client_mac: str, limit: int = 500) -> list[dict]:
        cur = await self.db.execute(
            """
            SELECT client_mac, ts, x, y, confidence, method, readings_json
            FROM positions WHERE client_mac = ? ORDER BY ts DESC LIMIT ?
            """,
            (client_mac.lower(), int(limit)),
        )
        rows = await cur.fetchall()
        result = []
        for row in reversed(rows):
            result.append({
                "client_mac": row["client_mac"],
                "ts": row["ts"],
                "x": row["x"],
                "y": row["y"],
                "confidence": row["confidence"],
                "method": row["method"],
                "readings": json.loads(row["readings_json"]),
            })
        return result

    async def latest_positions(self, limit: int = 100) -> list[dict]:
        cur = await self.db.execute(
            """
            SELECT p.client_mac, p.ts, p.x, p.y, p.confidence, p.method
            FROM positions p
            JOIN (SELECT client_mac, MAX(ts) AS max_ts FROM positions GROUP BY client_mac) latest
              ON p.client_mac = latest.client_mac AND p.ts = latest.max_ts
            ORDER BY p.ts DESC LIMIT ?
            """,
            (int(limit),),
        )
        rows = await cur.fetchall()
        return [dict(row) for row in rows]
