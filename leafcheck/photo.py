"""Checks on the photo itself, before any money is spent on it."""
from __future__ import annotations

import io

import numpy as np
from PIL import Image


def shrink(jpeg: bytes, side: int, quality: int = 80) -> bytes:
    """Longest side at most `side` pixels. The app does the same on the phone, to save data."""
    im = Image.open(io.BytesIO(jpeg)).convert("RGB")
    im.thumbnail((side, side), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "JPEG", quality=quality)
    return out.getvalue()


def measures(jpeg: bytes) -> dict[str, float]:
    im = Image.open(io.BytesIO(jpeg)).convert("RGB")
    im.thumbnail((400, 400), Image.LANCZOS)
    rgb = np.asarray(im, dtype=float)
    grey = rgb @ (0.299, 0.587, 0.114)
    lap = (grey[:-2, 1:-1] + grey[2:, 1:-1] + grey[1:-1, :-2] + grey[1:-1, 2:] - 4 * grey[1:-1, 1:-1])
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    # sharpness is divided by contrast, so that a dim photo is not called blurred
    return dict(sharp=float(lap.std() / (grey.std() + 1e-6)), light=float(grey.mean()),
                burnt=float((grey > 250).mean()), plant=float(((g > r) & (g > b)).mean()))


def problem(jpeg: bytes) -> str | None:
    """A reason to take the photo again, or None. The limits were set on training photos, see damage.py."""
    m = measures(jpeg)
    if m["light"] < 35:
        return "Too dark. Move into the light."
    if m["burnt"] > 0.25:
        return "Too bright. Turn away from the sun."
    if m["sharp"] < SHARP:
        return "Blurred. Hold still and tap the leaf to focus."
    return None


SHARP = 0.25  # the least sharp of 100 good photos measures 0.37, a slightly blurred one 0.10
