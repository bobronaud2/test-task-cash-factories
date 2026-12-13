CREATE TABLE profiles (
    id TEXT PRIMARY KEY,
    epoch INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE topics (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    payload TEXT NOT NULL,
    materials TEXT,
    prepared_at TEXT,
    attempted_at REAL NOT NULL DEFAULT 0
);
CREATE TABLE source_state (
    id INTEGER PRIMARY KEY CHECK(id=1),
    refreshed_at REAL NOT NULL DEFAULT 0,
    attempted_at REAL NOT NULL DEFAULT 0,
    error TEXT
);
INSERT INTO source_state(id) VALUES(1);
CREATE TABLE batches (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    topic_id TEXT NOT NULL REFERENCES topics(id),
    created_at TEXT NOT NULL,
    option_count INTEGER NOT NULL,
    topic_snapshot TEXT NOT NULL
);
CREATE TABLE quizzes (
    id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'draft',
    position INTEGER NOT NULL
);
CREATE TABLE revisions (
    quiz_id TEXT NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(quiz_id,number)
);
CREATE TABLE attempts (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    quiz_id TEXT NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    snapshot TEXT NOT NULL,
    answers TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    completed_at TEXT,
    score INTEGER,
    epoch INTEGER NOT NULL,
    FOREIGN KEY(quiz_id,revision) REFERENCES revisions(quiz_id,number)
);
CREATE INDEX attempts_profile ON attempts(profile_id,completed_at);
PRAGMA user_version=1;
