import os, shutil, sqlite3, time
import config

SCHEMA_VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS recipes(id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL, cuisine TEXT, category TEXT, theme TEXT DEFAULT 'default', data TEXT NOT NULL,
  source TEXT DEFAULT 'ai', created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS saved_recipes(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, UNIQUE(user_id,recipe_id));
CREATE TABLE IF NOT EXISTS favourites(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, UNIQUE(user_id,recipe_id));
CREATE TABLE IF NOT EXISTS shopping_list(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  item TEXT NOT NULL, quantity TEXT DEFAULT '', purchased INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS meal_planner(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, plan_date TEXT NOT NULL,
  slot TEXT NOT NULL CHECK(slot IN('Breakfast','Lunch','Dinner','Snacks')));
CREATE TABLE IF NOT EXISTS ingredient_uploads(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  filename TEXT, detected TEXT, confirmed TEXT, status TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS recipe_videos(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  recipe_id INTEGER NOT NULL REFERENCES recipes(id) ON DELETE CASCADE, model TEXT, prompt TEXT,
  status TEXT NOT NULL DEFAULT 'queued', video_path TEXT, error TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS ix_rec_user ON recipes(user_id);
CREATE INDEX IF NOT EXISTS ix_shop_user ON shopping_list(user_id);
CREATE INDEX IF NOT EXISTS ix_plan_user ON meal_planner(user_id, plan_date);
CREATE INDEX IF NOT EXISTS ix_vid_recipe ON recipe_videos(recipe_id);
"""

def connect(path=None):
    c = sqlite3.connect(path or config.DATABASE_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db(path=None):
    """Additive, idempotent migration. Backs up an existing DB first; never drops or rewrites tables."""
    path = path or config.DATABASE_PATH
    if os.path.exists(path) and os.path.getsize(path) > 0:
        v = sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0]
        if v < SCHEMA_VERSION:
            shutil.copy2(path, f"{path}.backup-{time.strftime('%Y%m%d-%H%M%S')}")
    c = connect(path)
    c.executescript(SCHEMA)
    c.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
    c.commit(); c.close()
