"""Score suggestions on 60 labelled requests: python -m eval.evaluate

"dev" requests (20) were used to choose settings; "test" requests (40) are for reporting. Set LLM_BASE_URL and
LLM_MODEL to score a language model as well.
"""
import json, os
from pathlib import Path
from server.suggest import embedder, retrieve, suggest

ROOT = Path(__file__).resolve().parent.parent


def score(split: str, answer) -> dict:
    rows = [r for r in json.loads((ROOT / "eval" / "requests.json").read_text(encoding="utf-8")) if r["split"] == split]
    ranks, missed = [], []
    for r in rows:
        names = answer(r["request"])[:3]
        rank = next((i for i, n in enumerate(names, 1) if n in r["suits"]), None)
        ranks.append(rank)
        if rank is None:
            missed.append(r["request"])
    n = len(rows)
    return {"requests": n, "first_pick_suits": round(sum(r == 1 for r in ranks) / n, 3), "one_of_three_suits": round(sum(r is not None for r in ranks) / n, 3), "missed": missed}


def main() -> None:
    es = [{**e, "id": i, "stars": None} for i, e in enumerate(json.loads((ROOT / "docs" / "seed.json").read_text(encoding="utf-8"))["eateries"], 1)]
    ways = {"words only": lambda q: [e["name"] for e in retrieve(q, es, 3, meaning=False)]}
    if embedder():
        ways["words + meaning"] = lambda q: [e["name"] for e in retrieve(q, es, 3)]
    if os.getenv("LLM_BASE_URL") and os.getenv("LLM_MODEL"):
        fell_back = []

        def with_model(q):
            r = suggest(q, es)
            if r["by"] != "model":
                fell_back.append(q)
            return [p["name"] for p in r["picks"]]
        ways["search + " + os.environ["LLM_MODEL"]] = with_model
    for name, f in ways.items():
        for split in ("dev", "test"):
            print(name, "|", split, "|", score(split, f))
    if len(ways) > 2:
        print("answered by search because the model gave nothing usable:", len(fell_back))


if __name__ == "__main__":
    main()
