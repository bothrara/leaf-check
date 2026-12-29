"""The alternative to a language model: a small network that already knows shapes, plus a classifier trained on labelled leaves.

python -m leafcheck.trained --split validation
"""
from __future__ import annotations

import argparse
import json
import random

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from torchvision.models import MobileNet_V3_Large_Weights, mobilenet_v3_large

from .data import LABELS, ROOT, load

SIZES = (3, 10, 30, 100, 341)
_net = None


def features(photos) -> np.ndarray:
    global _net
    w = MobileNet_V3_Large_Weights.IMAGENET1K_V2
    if _net is None:
        _net = mobilenet_v3_large(weights=w).eval()
        _net.classifier = torch.nn.Identity()
    t = w.transforms()
    with torch.no_grad():
        return np.concatenate([_net(torch.stack([t(p.image()) for p in photos[k:k + 32]])).numpy() for k in range(0, len(photos), 32)])


def fit(x, y):
    return make_pipeline(StandardScaler(), LogisticRegression(C=0.01, max_iter=2000)).fit(x, y)


def curve(split: str, draws: int = 10) -> dict:
    """Share right when only n labelled photos per class are available. The mean of several random draws."""
    train, test = load("train"), load(split)
    x, y = features(train), np.array([p.label for p in train])
    xt, yt = features(test), np.array([p.label for p in test])
    out = {}
    for n in SIZES:
        got = []
        for d in range(1 if n == max(SIZES) else draws):
            r = random.Random(d)
            i = np.concatenate([r.sample(list(np.flatnonzero(y == k)), min(n, int((y == k).sum()))) for k in LABELS])
            got.append(float((fit(x[i], y[i]).predict(xt) == yt).mean()))
        out[n] = dict(mean=round(float(np.mean(got)), 3), low=round(min(got), 3), high=round(max(got), 3))
    return out


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--split", default="validation")
    a = a.parse_args()
    c = curve(a.split)
    (ROOT / "results" / f"trained_{a.split}.json").write_text(json.dumps(c, indent=1))
    print(a.split, c)
