"""python -m leafcheck.bench --split validation --version v2 --side 500"""
from __future__ import annotations

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from .data import LABELS, ROOT, load
from .model import MODEL, ask
from .photo import shrink
from .prompts import SYSTEM, content


def parse(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        j = json.loads(m[0]) if m else {}
    except json.JSONDecodeError:
        j = {}
    if j.get("label") not in LABELS:
        return {"label": None, "sure": 0, "seen": text[:80]}
    return {"label": j["label"], "sure": int(j.get("sure", 0)), "seen": str(j.get("seen", ""))}


def check(jpeg: bytes, version: str, side: int, model: str = MODEL) -> dict:
    r = ask(SYSTEM, content(version, shrink(jpeg, side)), model)
    return {**parse(r.text), "usd": r.usd, "seconds": round(r.seconds, 2)}


def summary(rows: list[dict]) -> dict:
    n = len(rows)
    out = dict(n=n, right=sum(r["label"] == r["truth"] for r in rows), usd=round(sum(r["usd"] for r in rows) / n, 5))
    for y in LABELS:
        t = [r for r in rows if r["truth"] == y]
        out[y] = f"{sum(r['label'] == y for r in t)}/{len(t)}"
    out["share"] = round(out["right"] / n, 3)
    return out


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--split", default="validation")
    a.add_argument("--version", default="v2")
    a.add_argument("--side", type=int, default=500)
    a.add_argument("--model", default=MODEL)
    a.add_argument("--workers", type=int, default=8)
    a = a.parse_args()
    name = f"{a.split}_{a.version}_{a.side}_{a.model}"
    # every answer is saved at once, so a run that breaks off continues where it stopped and pays for nothing twice
    part = ROOT / "results" / f"{name}.partial.jsonl"
    done = {r["id"]: r for r in map(json.loads, part.read_text().splitlines())} if part.exists() else {}
    lock = Lock()

    def one(p) -> dict:
        if p.id not in done:
            row = {"id": p.id, "truth": p.label, **check(p.jpeg, a.version, a.side, a.model)}
            with lock, part.open("a") as f:
                f.write(json.dumps(row) + "\n")
            done[p.id] = row
        return done[p.id]

    with ThreadPoolExecutor(a.workers) as pool:
        rows = list(pool.map(one, load(a.split)))
    (ROOT / "results" / f"{name}.json").write_text(json.dumps(rows, indent=0))
    part.unlink()
    print(name, summary(rows))


if __name__ == "__main__":
    main()
