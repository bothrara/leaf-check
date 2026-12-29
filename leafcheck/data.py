"""The ibean photos: bean leaves taken with a phone in Ugandan fields, labelled on the spot by crop experts (MIT license)."""
from __future__ import annotations

import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

LABELS = ("angular_leaf_spot", "bean_rust", "healthy")
ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Photo:
    id: str
    label: str
    jpeg: bytes

    def image(self) -> Image.Image:
        return Image.open(io.BytesIO(self.jpeg)).convert("RGB")


@lru_cache
def load(split: str) -> tuple[Photo, ...]:
    """split is train, validation or test."""
    table = pq.read_table(ROOT / "data" / f"{split}.parquet")
    return tuple(Photo(f"{split}-{i}", LABELS[y], b["bytes"])
                 for i, (b, y) in enumerate(zip(table["image"].to_pylist(), table["labels"].to_pylist())))
