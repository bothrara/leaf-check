"""How many bad photos does the check stop, and how many good ones does it turn away? No model is called.

python -m leafcheck.damage --split train
"""
import argparse
import io

from PIL import Image, ImageEnhance, ImageFilter

from .data import load
from .photo import measures, problem

DAMAGE = dict(none=lambda i: i, blur_2=lambda i: i.filter(ImageFilter.GaussianBlur(2)), blur_4=lambda i: i.filter(ImageFilter.GaussianBlur(4)),
              dark=lambda i: ImageEnhance.Brightness(i).enhance(0.2), burnt=lambda i: ImageEnhance.Brightness(i).enhance(3.5))


def jpeg(im: Image.Image) -> bytes:
    b = io.BytesIO()
    im.save(b, "JPEG", quality=80)
    return b.getvalue()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--split", default="train")
    photos = load(a.parse_args().split)
    for name, f in DAMAGE.items():
        js = [jpeg(f(p.image())) for p in photos]
        s = sorted(measures(j)["sharp"] for j in js)
        print(f"{name:7} sent back {sum(problem(j) is not None for j in js)}/{len(js)}   sharpness 1%, 50%, 99%: "
              + ", ".join(f"{s[int(len(s) * q)]:.3f}" for q in (0.01, 0.5, 0.99)))
