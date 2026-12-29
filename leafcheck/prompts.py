"""The prompt versions, oldest first. Each one was written after reading the mistakes of the one before on the validation photos."""
from __future__ import annotations

import random

from .data import LABELS, load
from .model import image_block
from .photo import shrink

SYSTEM = "You check photos of bean leaves taken with a phone in a field."
ANSWER = ('Reply with one JSON object and nothing else: {"seen": "<what is on the leaf, at most 20 words>", '
          '"label": "angular_leaf_spot" | "bean_rust" | "healthy", "sure": <0 to 100>}')

V1 = "Does this bean leaf have angular leaf spot, bean rust, or is it healthy?"

V2 = """Look at the leaf in the middle of the photo and decide which of these it shows.

angular_leaf_spot: brown or grey patches with straight sides, because the veins stop them. Often several patches join, and the leaf around them turns yellow.
bean_rust: many small round raised dots, rust brown, often with a thin pale or yellow ring. They can be as small as a pinhead.
healthy: even green. Light reflections, dust, soil, small holes and raised veins are not disease.

First describe the marks you see, then decide."""

V3 = """The first photos are references, labelled by a crop expert. Compare the last photo with them.

""" + V2


def content(version: str, jpeg: bytes) -> list[dict]:
    text = lambda t: {"type": "text", "text": t}  # noqa: E731
    if version == "v1":
        return [image_block(jpeg), text(V1 + "\n" + ANSWER)]
    if version == "v2":
        return [image_block(jpeg), text(V2 + "\n" + ANSWER)]
    if version.startswith("v3"):
        n = int(version.split("-")[1]) if "-" in version else 3
        blocks = []
        for k, p in enumerate(references(n)):
            blocks += [text(f"Reference {k + 1}, {p.label}:"), image_block(shrink(p.jpeg, 400))]
        return blocks + [text("The photo to check:"), image_block(jpeg), text(V3 + "\n" + ANSWER)]
    raise ValueError(version)


def references(per_label: int, seed: int = 7) -> list:
    """Reference photos come from the training split only, drawn by a fixed seed and not picked by hand."""
    r = random.Random(seed)
    by = {y: [p for p in load("train") if p.label == y] for y in LABELS}
    picked = {y: r.sample(by[y], 12)[:per_label] for y in LABELS}
    return [picked[y][k] for k in range(per_label) for y in LABELS]
