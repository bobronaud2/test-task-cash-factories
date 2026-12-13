CREATE TABLE profiles (
    id TEXT PRIMARY KEY,
    created_at TEXT NOT NULL,
    last_visit TEXT NOT NULL,
    story_step INTEGER NOT NULL DEFAULT 0,
    mood INTEGER NOT NULL DEFAULT 0,
    energy INTEGER NOT NULL DEFAULT 3,
    epoch INTEGER NOT NULL DEFAULT 0,
    mode TEXT NOT NULL DEFAULT 'demo'
);
CREATE TABLE events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    step INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL,
    mood_delta INTEGER NOT NULL,
    mood_after INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(profile_id,step)
);
CREATE TABLE memories (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    value TEXT NOT NULL,
    source_message_id TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE(profile_id,kind)
);
CREATE TABLE articles (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    description TEXT NOT NULL,
    published_at TEXT NOT NULL,
    mode TEXT NOT NULL
);
CREATE TABLE source_state (
    id INTEGER PRIMARY KEY CHECK(id=1),
    attempted_at REAL NOT NULL DEFAULT 0,
    success_at REAL,
    error TEXT
);
INSERT INTO source_state(id) VALUES(1);
CREATE TABLE turns (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    client_key TEXT NOT NULL,
    mode TEXT NOT NULL,
    text TEXT NOT NULL,
    article_snapshot TEXT,
    status TEXT NOT NULL,
    error TEXT,
    created_at TEXT NOT NULL,
    started_at TEXT NOT NULL,
    UNIQUE(profile_id,client_key)
);
CREATE TABLE messages (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    id TEXT UNIQUE NOT NULL,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    turn_id TEXT REFERENCES turns(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    topic TEXT NOT NULL,
    metadata TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE feedback (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    message_id TEXT NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
    epoch INTEGER NOT NULL,
    style TEXT NOT NULL,
    topic_vote INTEGER NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(profile_id,message_id,epoch)
);
CREATE INDEX message_profile ON messages(profile_id,seq);
CREATE INDEX turn_profile ON turns(profile_id,status);
PRAGMA user_version=1;
