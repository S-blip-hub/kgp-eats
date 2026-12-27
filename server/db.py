"""SQLite storage for KGP Eats."""
import hashlib, json, os, secrets, sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, role TEXT NOT NULL CHECK(role IN ('customer','owner')), pw BLOB NOT NULL, salt BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS eateries(id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, area TEXT NOT NULL, price TEXT NOT NULL CHECK(price IN ('low','mid','high','na')), about TEXT NOT NULL, tags TEXT NOT NULL, source TEXT, owner_id INTEGER REFERENCES users(id));
CREATE TABLE IF NOT EXISTS menu(id INTEGER PRIMARY KEY, eatery_id INTEGER NOT NULL REFERENCES eateries(id) ON DELETE CASCADE, item TEXT NOT NULL, rupees INTEGER CHECK(rupees IS NULL OR rupees BETWEEN 1 AND 5000), UNIQUE(eatery_id, item));
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY, eatery_id INTEGER NOT NULL REFERENCES eateries(id) ON DELETE CASCADE, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5), body TEXT NOT NULL, at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(eatery_id, user_id));
CREATE INDEX IF NOT EXISTS comments_by_eatery ON comments(eatery_id);
"""


def connect(path=None) -> sqlite3.Connection:
    con = sqlite3.connect(path or os.getenv("KGP_EATS_DB", ROOT / "kgp_eats.db"), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    if not con.execute("SELECT 1 FROM eateries").fetchone():
        for e in json.loads((ROOT / "docs/seed.json").read_text(encoding="utf-8"))["eateries"]:
            i = con.execute("INSERT INTO eateries(name,area,price,about,tags,source) VALUES(?,?,?,?,?,?)",
                            (e["name"], e["area"], e["price"], e["about"], ",".join(e["tags"]), e["source"])).lastrowid
            con.executemany("INSERT INTO menu(eatery_id,item) VALUES(?,?)", [(i, m) for m in e["menu"]])
        con.commit()
    return con


def hash_password(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def new_token() -> tuple[str, str]:
    t = secrets.token_urlsafe(32)
    return t, hashlib.sha256(t.encode()).hexdigest()  # only the hash is stored
