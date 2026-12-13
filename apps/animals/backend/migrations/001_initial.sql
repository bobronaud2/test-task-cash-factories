CREATE TABLE profiles (
    id TEXT PRIMARY KEY,
    epoch INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE observations (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    client_key TEXT NOT NULL,
    species TEXT NOT NULL,
    input TEXT NOT NULL,
    result TEXT NOT NULL,
    context_key TEXT NOT NULL,
    epoch INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(profile_id,client_key)
);
CREATE TABLE feedback (
    observation_id TEXT NOT NULL REFERENCES observations(id) ON DELETE CASCADE,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    rule_id TEXT NOT NULL,
    epoch INTEGER NOT NULL,
    value INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY(observation_id,rule_id,epoch)
);
CREATE INDEX observations_profile ON observations(profile_id,created_at);
CREATE INDEX feedback_profile ON feedback(profile_id,epoch);
PRAGMA user_version=1;
