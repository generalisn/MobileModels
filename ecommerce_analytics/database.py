import aiosqlite
import os

DB_PATH = os.environ.get("DB_PATH", "analytics.db")


async def get_db():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
        CREATE TABLE IF NOT EXISTS conversations (
            id          TEXT PRIMARY KEY,
            session_id  TEXT NOT NULL,
            agent_id    TEXT,
            agent_name  TEXT,
            customer_id TEXT,
            channel     TEXT DEFAULT 'chat',
            started_at  TEXT NOT NULL,
            ended_at    TEXT,
            status      TEXT DEFAULT 'open',
            tags        TEXT DEFAULT '[]',
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS messages (
            id              TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL REFERENCES conversations(id),
            role            TEXT NOT NULL CHECK(role IN ('agent','customer','system')),
            content         TEXT NOT NULL,
            sent_at         TEXT NOT NULL,
            response_time_s REAL
        );

        CREATE TABLE IF NOT EXISTS opportunity_results (
            id              TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL REFERENCES conversations(id),
            opportunity_type TEXT NOT NULL,
            confidence      REAL NOT NULL,
            signals         TEXT DEFAULT '[]',
            product_hints   TEXT DEFAULT '[]',
            priority        TEXT DEFAULT 'medium',
            processed_at    TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS quality_results (
            id                  TEXT PRIMARY KEY,
            conversation_id     TEXT NOT NULL REFERENCES conversations(id),
            total_score         REAL NOT NULL,
            response_time_score REAL,
            resolution_score    REAL,
            attitude_score      REAL,
            compliance_score    REAL,
            empathy_score       REAL,
            first_response_s    REAL,
            avg_response_s      REAL,
            message_count       INTEGER,
            violations          TEXT DEFAULT '[]',
            highlights          TEXT DEFAULT '[]',
            grade               TEXT,
            processed_at        TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS alert_rules (
            id          TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            rule_type   TEXT NOT NULL,
            condition   TEXT NOT NULL,
            threshold   REAL,
            enabled     INTEGER DEFAULT 1,
            created_at  TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS alert_events (
            id          TEXT PRIMARY KEY,
            rule_id     TEXT REFERENCES alert_rules(id),
            conv_id     TEXT REFERENCES conversations(id),
            description TEXT,
            severity    TEXT DEFAULT 'info',
            fired_at    TEXT DEFAULT (datetime('now')),
            resolved    INTEGER DEFAULT 0
        );
        """)
        await db.commit()
