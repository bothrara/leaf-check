"""python -m leafcheck.fetch   downloads the photos (180 MB) from Hugging Face"""
import urllib.request

from .data import ROOT

URL = "https://huggingface.co/datasets/AI-Lab-Makerere/beans/resolve/main/data/{}-00000-of-00001.parquet"

if __name__ == "__main__":
    (ROOT / "data").mkdir(exist_ok=True)
    for split in ("train", "validation", "test"):
        to = ROOT / "data" / f"{split}.parquet"
        if not to.exists():
            part = to.with_suffix(".part")
            urllib.request.urlretrieve(URL.format(split), part)
            part.rename(to)
        print(to.name, to.stat().st_size)
