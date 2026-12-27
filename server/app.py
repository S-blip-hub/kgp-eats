"""KGP Eats API. Run: uvicorn server.app:app --reload"""
import hashlib, hmac, os, secrets, sqlite3, time
from typing import Literal, Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .db import ROOT, connect, hash_password, new_token
from .suggest import suggest

WEEK = 7 * 24 * 3600


class Credentials(BaseModel):
    name: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_. ]+$")
    password: str = Field(min_length=8, max_length=100)


class SignUp(Credentials):
    role: Literal["customer", "owner"] = "customer"


class Eatery(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    area: str = Field(min_length=2, max_length=80)
    price: Literal["low", "mid", "high"]
    about: str = Field(min_length=5, max_length=200)
    tags: list[str] = Field(default=[], max_length=6)


class Item(BaseModel):
    item: str = Field(min_length=2, max_length=60)
    rupees: Optional[int] = Field(default=None, ge=1, le=5000)


class Comment(BaseModel):
    stars: int = Field(ge=1, le=5)
    body: str = Field(min_length=3, max_length=500)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=300)


def create_app(db_path=None) -> FastAPI:
    app, con = FastAPI(title="KGP Eats"), connect(db_path)

    def user(authorization: str = Header(default="")) -> sqlite3.Row:
        h = hashlib.sha256(authorization.removeprefix("Bearer ").encode()).hexdigest()
        u = con.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE token_hash=? AND expires>?", (h, int(time.time()))).fetchone()
        if not u:
            raise HTTPException(401, "Please sign in")
        return u

    def owner(u=Depends(user)):
        if u["role"] != "owner":
            raise HTTPException(403, "Only owner accounts can do this")
        return u

    def mine(eatery_id: int, u) -> None:
        e = con.execute("SELECT owner_id FROM eateries WHERE id=?", (eatery_id,)).fetchone()
        if not e:
            raise HTTPException(404, "No such eatery")
        if e["owner_id"] != u["id"]:
            raise HTTPException(403, "You can only change your own eatery")

    def session(uid: int, name: str, role: str) -> dict:
        token, h = new_token()
        con.execute("DELETE FROM sessions WHERE expires<?", (int(time.time()),))
        con.execute("INSERT INTO sessions VALUES(?,?,?)", (h, uid, int(time.time()) + WEEK)); con.commit()
        return {"token": token, "name": name, "role": role}

    def listing() -> list[dict]:
        rows = con.execute("""SELECT e.*, (SELECT ROUND(AVG(stars),1) FROM comments c WHERE c.eatery_id=e.id) stars,
            (SELECT COUNT(*) FROM comments c WHERE c.eatery_id=e.id) reviews,
            (SELECT GROUP_CONCAT(item,'|') FROM menu m WHERE m.eatery_id=e.id) menu FROM eateries e ORDER BY e.name COLLATE NOCASE""").fetchall()
        return [{**{k: r[k] for k in ("id", "name", "area", "price", "about", "source", "stars", "reviews")},
                 "tags": [t for t in r["tags"].split(",") if t], "menu": (r["menu"] or "").split("|") if r["menu"] else []} for r in rows]

    @app.post("/api/signup", status_code=201)
    def signup(b: SignUp):
        salt = secrets.token_bytes(16)
        try:
            uid = con.execute("INSERT INTO users(name,role,pw,salt) VALUES(?,?,?,?)", (b.name, b.role, hash_password(b.password, salt), salt)).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "That name is taken")
        return session(uid, b.name, b.role)

    @app.post("/api/login")
    def login(b: Credentials):
        u = con.execute("SELECT * FROM users WHERE name=?", (b.name,)).fetchone()
        ok = hmac.compare_digest(hash_password(b.password, u["salt"] if u else b"0" * 16), u["pw"] if u else b"0" * 64)
        if not (u and ok):
            raise HTTPException(401, "Wrong name or password")
        return session(u["id"], u["name"], u["role"])

    @app.post("/api/logout", status_code=204)
    def logout(authorization: str = Header(default="")):
        con.execute("DELETE FROM sessions WHERE token_hash=?", (hashlib.sha256(authorization.removeprefix("Bearer ").encode()).hexdigest(),)); con.commit()

    @app.get("/api/eateries")
    def eateries():
        return listing()

    @app.get("/api/eateries/{eid}")
    def eatery(eid: int):
        e = next((x for x in listing() if x["id"] == eid), None)
        if not e:
            raise HTTPException(404, "No such eatery")
        e["menu"] = [dict(r) for r in con.execute("SELECT id,item,rupees FROM menu WHERE eatery_id=? ORDER BY item", (eid,))]
        e["comments"] = [dict(r) for r in con.execute("SELECT c.id,u.name,c.stars,c.body,c.at FROM comments c JOIN users u ON u.id=c.user_id WHERE eatery_id=? ORDER BY c.id DESC", (eid,))]
        o = con.execute("SELECT u.name FROM eateries e JOIN users u ON u.id=e.owner_id WHERE e.id=?", (eid,)).fetchone()
        return {**e, "owner": o["name"] if o else None}

    @app.post("/api/eateries", status_code=201)
    def add_eatery(b: Eatery, u=Depends(owner)):
        try:
            i = con.execute("INSERT INTO eateries(name,area,price,about,tags,owner_id) VALUES(?,?,?,?,?,?)",
                            (b.name, b.area, b.price, b.about, ",".join(t.replace(",", " ") for t in b.tags), u["id"])).lastrowid
        except sqlite3.IntegrityError:
            raise HTTPException(409, "An eatery with that name is already listed")
        con.commit()
        return {"id": i}

    @app.post("/api/eateries/{eid}/menu", status_code=201)
    def set_item(eid: int, b: Item, u=Depends(owner)):
        mine(eid, u)
        con.execute("INSERT INTO menu(eatery_id,item,rupees) VALUES(?,?,?) ON CONFLICT(eatery_id,item) DO UPDATE SET rupees=excluded.rupees", (eid, b.item, b.rupees)); con.commit()
        return {"ok": True}

    @app.delete("/api/eateries/{eid}/menu/{item_id}", status_code=204)
    def drop_item(eid: int, item_id: int, u=Depends(owner)):
        mine(eid, u); con.execute("DELETE FROM menu WHERE id=? AND eatery_id=?", (item_id, eid)); con.commit()

    @app.post("/api/eateries/{eid}/comments", status_code=201)
    def comment(eid: int, b: Comment, u=Depends(user)):
        e = con.execute("SELECT owner_id FROM eateries WHERE id=?", (eid,)).fetchone()
        if not e:
            raise HTTPException(404, "No such eatery")
        if e["owner_id"] == u["id"]:
            raise HTTPException(403, "Owners cannot rate their own eatery")
        con.execute("""INSERT INTO comments(eatery_id,user_id,stars,body) VALUES(?,?,?,?)
            ON CONFLICT(eatery_id,user_id) DO UPDATE SET stars=excluded.stars, body=excluded.body, at=CURRENT_TIMESTAMP""", (eid, u["id"], b.stars, b.body)); con.commit()
        return {"ok": True}

    @app.delete("/api/comments/{cid}", status_code=204)
    def uncomment(cid: int, u=Depends(user)):
        if not con.execute("DELETE FROM comments WHERE id=? AND user_id=?", (cid, u["id"])).rowcount:
            raise HTTPException(404, "You have no such comment")
        con.commit()

    @app.get("/api/owner/summary")
    def summary(u=Depends(owner)):
        return [dict(r) for r in con.execute("""SELECT e.id, e.name, COUNT(c.id) reviews, ROUND(AVG(c.stars),1) stars, COALESCE(SUM(c.stars<=2),0) low_ratings
            FROM eateries e LEFT JOIN comments c ON c.eatery_id=e.id WHERE e.owner_id=? GROUP BY e.id ORDER BY e.name""", (u["id"],))]

    @app.post("/api/suggest")
    def suggestions(b: Question):
        es = listing()
        for r in con.execute("SELECT eatery_id, GROUP_CONCAT(body,' ') t FROM comments GROUP BY eatery_id"):
            next(e for e in es if e["id"] == r["eatery_id"])["comments"] = r["t"]
        return suggest(b.question, es)

    app.mount("/", StaticFiles(directory=ROOT / "docs", html=True))
    return app


app = create_app() if os.getenv("KGP_EATS_TEST") is None else None
