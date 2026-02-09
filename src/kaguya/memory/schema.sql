PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS facts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    importance INTEGER NOT NULL DEFAULT 3 CHECK (importance BETWEEN 1 AND 10)
);

CREATE INDEX IF NOT EXISTS idx_facts_importance_updated
    ON facts(importance DESC, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_facts_tags
    ON facts(tags);

CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT NOT NULL UNIQUE,
    value TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    importance INTEGER NOT NULL DEFAULT 4 CHECK (importance BETWEEN 1 AND 10)
);

CREATE INDEX IF NOT EXISTS idx_preferences_importance_updated
    ON preferences(importance DESC, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_preferences_tags
    ON preferences(tags);

CREATE TABLE IF NOT EXISTS knowledge_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    importance INTEGER NOT NULL DEFAULT 3 CHECK (importance BETWEEN 1 AND 10)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_items_importance_updated
    ON knowledge_items(importance DESC, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_knowledge_items_tags
    ON knowledge_items(tags);

CREATE TABLE IF NOT EXISTS session_summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_label TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    importance INTEGER NOT NULL DEFAULT 2 CHECK (importance BETWEEN 1 AND 10)
);

CREATE INDEX IF NOT EXISTS idx_session_summaries_importance_updated
    ON session_summaries(importance DESC, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_session_summaries_tags
    ON session_summaries(tags);
