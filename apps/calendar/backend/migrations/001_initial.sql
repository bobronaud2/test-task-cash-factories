BEGIN IMMEDIATE;
CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL DEFAULT '',
    birth_date TEXT,
    timezone TEXT NOT NULL,
    interests TEXT NOT NULL DEFAULT '[]',
    epoch INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY,
    profile_id INTEGER NOT NULL REFERENCES profiles(id),
    title TEXT NOT NULL,
    created_on TEXT NOT NULL,
    archived_on TEXT
);
CREATE TABLE IF NOT EXISTS entries (
    habit_id INTEGER NOT NULL REFERENCES habits(id),
    day TEXT NOT NULL,
    PRIMARY KEY (habit_id, day)
);
CREATE TABLE IF NOT EXISTS rituals (
    profile_id INTEGER NOT NULL REFERENCES profiles(id),
    day TEXT NOT NULL,
    tarot INTEGER,
    dice INTEGER,
    rolls INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (profile_id, day)
);
CREATE TABLE IF NOT EXISTS articles (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    topic TEXT NOT NULL,
    published_at TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('live', 'examples')),
    UNIQUE (url, mode)
);
CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    last_attempt REAL NOT NULL DEFAULT 0,
    success_at REAL,
    error TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    profile_id INTEGER NOT NULL REFERENCES profiles(id),
    article_id TEXT NOT NULL REFERENCES articles(id),
    epoch INTEGER NOT NULL,
    value INTEGER NOT NULL CHECK (value IN (-1, 0, 1)),
    updated_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, article_id, epoch)
);
CREATE INDEX IF NOT EXISTS habits_profile ON habits(profile_id);
CREATE INDEX IF NOT EXISTS articles_mode_date ON articles(mode, published_at);
PRAGMA user_version = 1;
COMMIT;
