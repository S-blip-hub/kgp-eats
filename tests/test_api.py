import os
os.environ["KGP_EATS_TEST"] = "1"
import pytest
from fastapi.testclient import TestClient
from server.app import create_app
from server.suggest import retrieve, suggest


@pytest.fixture
def c(tmp_path):
    return TestClient(create_app(tmp_path / "t.db"))


def join(c, name, role="customer"):
    r = c.post("/api/signup", json={"name": name, "password": "longenough", "role": role})
    assert r.status_code == 201
    return {"Authorization": "Bearer " + r.json()["token"]}


def find(c, name):
    return next(e for e in c.get("/api/eateries").json() if e["name"] == name)


def test_list_and_detail(c):
    es = c.get("/api/eateries").json()
    assert len(es) == 24 and all(e["area"] and e["menu"] for e in es)
    d = c.get(f"/api/eateries/{es[0]['id']}").json()
    assert d["menu"][0]["item"] and d["comments"] == []
    assert c.get("/api/eateries/999").status_code == 404


def test_comments_need_an_account_and_count_once(c):
    i = find(c, "Sahara")["id"]
    assert c.post(f"/api/eateries/{i}/comments", json={"stars": 5, "body": "Good biryani"}).status_code == 401
    a, b = join(c, "asha"), join(c, "ravi")
    for h, s in ((a, 5), (b, 2), (b, 4)):
        assert c.post(f"/api/eateries/{i}/comments", json={"stars": s, "body": "Good biryani"}, headers=h).status_code == 201
    e = find(c, "Sahara")
    assert (e["stars"], e["reviews"]) == (4.5, 2)
    cid = next(x["id"] for x in c.get(f"/api/eateries/{i}").json()["comments"] if x["name"] == "asha")
    assert c.delete(f"/api/comments/{cid}", headers=b).status_code == 404
    assert c.delete(f"/api/comments/{cid}", headers=a).status_code == 204


def test_owner_rules(c):
    o, p, cust = join(c, "owner one", "owner"), join(c, "owner two", "owner"), join(c, "meera")
    new = {"name": "Test Cafe", "area": "Tech Market", "price": "low", "about": "A place for tests", "tags": ["Snacks"]}
    assert c.post("/api/eateries", json=new, headers=cust).status_code == 403
    i = c.post("/api/eateries", json=new, headers=o).json()["id"]
    assert c.post("/api/eateries", json=new, headers=o).status_code == 409
    assert c.post(f"/api/eateries/{i}/menu", json={"item": "Tea", "rupees": 10}, headers=p).status_code == 403
    assert c.post(f"/api/eateries/{i}/menu", json={"item": "Tea", "rupees": 10}, headers=o).status_code == 201
    assert c.post(f"/api/eateries/{i}/menu", json={"item": "Tea", "rupees": 12}, headers=o).status_code == 201
    assert [(m["item"], m["rupees"]) for m in c.get(f"/api/eateries/{i}").json()["menu"]] == [("Tea", 12)]
    assert c.post(f"/api/eateries/{i}/comments", json={"stars": 5, "body": "I am great"}, headers=o).status_code == 403
    c.post(f"/api/eateries/{i}/comments", json={"stars": 2, "body": "Tea was cold"}, headers=cust)
    assert c.get("/api/owner/summary", headers=o).json() == [{"id": i, "name": "Test Cafe", "reviews": 1, "stars": 2.0, "low_ratings": 1}]


def test_login(c):
    h = join(c, "nikhil")
    assert c.post("/api/signup", json={"name": "NIKHIL", "password": "longenough"}).status_code == 409
    assert c.post("/api/login", json={"name": "nikhil", "password": "wrong-one"}).status_code == 401
    assert c.post("/api/login", json={"name": "nikhil", "password": "longenough"}).json()["role"] == "customer"
    assert c.post("/api/signup", json={"name": "x y", "password": "short"}).status_code == 422
    c.post("/api/logout", headers=h)
    assert c.post("/api/eateries/1/comments", json={"stars": 5, "body": "hello"}, headers=h).status_code == 401


def test_search_suggestions(c):
    r = c.post("/api/suggest", json={"question": "cheap paratha near Nalanda"}).json()
    assert r["by"] == "search" and r["picks"][0]["name"] == "MFS Canteen"
    assert c.post("/api/suggest", json={"question": "biryani"}).json()["picks"][0]["name"] in ("Sahara", "HJB Canteen")
    assert c.post("/api/suggest", json={"question": "qwerty zxcvb"}).json()["picks"] == []


def test_model_can_only_pick_what_it_was_shown(c):
    es = c.get("/api/eateries").json()
    ok = retrieve("biryani", es)[0]["id"]
    assert suggest("biryani", es, lambda q, o: [{"id": 9999, "why": "made up"}, {"id": ok, "why": "known for biryani"}])["picks"] == [{"id": ok, "name": next(e["name"] for e in es if e["id"] == ok), "why": "known for biryani"}]
    def broken(q, o): raise TimeoutError
    assert suggest("biryani", es, broken)["by"] == "search"


def test_search_by_meaning(c):
    from server.suggest import embedder
    if embedder():  # "thick shake" shares no word with "milkshakes"
        assert "Keventers" in [p["name"] for p in c.post("/api/suggest", json={"question": "thick shake"}).json()["picks"]]
