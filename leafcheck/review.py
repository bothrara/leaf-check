"""Which answers should an expert see? The limit of 80 was fixed before this table was run on either split.

python -m leafcheck.review
"""
from __future__ import annotations

import json

from .data import ROOT

RUN = "v1_500_claude-sonnet-5-6"
LIMIT = 80


def rows(split: str, run: str = RUN) -> list[dict]:
    return json.loads((ROOT / "results" / f"{split}_{run}.json").read_text())


def split_by(rs: list[dict], limit: int) -> dict:
    kept = [r for r in rs if r["sure"] >= limit]
    return dict(limit=limit, answered=len(kept), right=sum(r["label"] == r["truth"] for r in kept), to_expert=len(rs) - len(kept),
                sick_called_healthy=sum(r["label"] == "healthy" != r["truth"] for r in kept))


if __name__ == "__main__":
    for run in (RUN, "v1_500_claude-haiku-4-5"):
        for s in ("validation", "test"):
            try:
                rs = rows(s, run)
            except FileNotFoundError:
                continue
            for k in (0, 60, 70, 75, 80, 85, 90):
                print(run, s, split_by(rs, k))
