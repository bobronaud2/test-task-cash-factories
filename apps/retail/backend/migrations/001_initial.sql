CREATE TABLE profiles (
    id TEXT PRIMARY KEY,
    day INTEGER NOT NULL DEFAULT 0,
    stage INTEGER NOT NULL DEFAULT 1,
    epoch INTEGER NOT NULL DEFAULT 0,
    wallet INTEGER NOT NULL DEFAULT 0 CHECK(wallet>=0),
    seed INTEGER NOT NULL,
    last_report TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE stores (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    level INTEGER NOT NULL DEFAULT 1,
    cash INTEGER NOT NULL DEFAULT 0 CHECK(cash>=0),
    opened_day INTEGER NOT NULL
);
CREATE TABLE inventory (
    store_id TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK(quantity>=0),
    price INTEGER NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 0,
    threshold INTEGER NOT NULL DEFAULT 5,
    target INTEGER NOT NULL DEFAULT 25,
    PRIMARY KEY(store_id,product_id)
);
CREATE TABLE operations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    store_id TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    batch_id TEXT NOT NULL,
    day INTEGER NOT NULL,
    type TEXT NOT NULL,
    product_id TEXT,
    quantity INTEGER NOT NULL DEFAULT 0,
    quantity_delta INTEGER NOT NULL DEFAULT 0,
    amount INTEGER NOT NULL,
    unit_price INTEGER NOT NULL DEFAULT 0,
    profit_delta INTEGER NOT NULL DEFAULT 0,
    cash_after INTEGER NOT NULL,
    stock_after INTEGER,
    note TEXT NOT NULL,
    metadata TEXT NOT NULL,
    search_text TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE demand_stats (
    store_id TEXT NOT NULL REFERENCES stores(id) ON DELETE CASCADE,
    product_id TEXT NOT NULL,
    epoch INTEGER NOT NULL,
    requested INTEGER NOT NULL DEFAULT 0,
    sold INTEGER NOT NULL DEFAULT 0,
    lost INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(store_id,product_id,epoch)
);
CREATE TABLE commands (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    client_key TEXT NOT NULL,
    signature TEXT NOT NULL,
    receipt TEXT NOT NULL,
    PRIMARY KEY(profile_id,client_key)
);
CREATE INDEX operations_store_day ON operations(store_id,day,id);
CREATE INDEX operations_profile ON operations(profile_id,id);
CREATE INDEX stores_profile ON stores(profile_id);
PRAGMA user_version=1;
