"""The web app: a phone page that takes a photo, and one endpoint that checks it.

uvicorn leafcheck.app:app
"""
from __future__ import annotations

import os
import sqlite3
import time
from contextlib import closing
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from PIL import UnidentifiedImageError

from . import bench
from .data import ROOT
from .photo import problem
from .review import LIMIT

MODEL = os.environ.get("LEAF_APP_MODEL", "claude-sonnet-5-6")
BUDGET = float(os.environ.get("LEAF_DAILY_USD", "1.00"))
DB = Path(os.environ.get("LEAF_DB", ROOT / "checks.db"))
MAX_BYTES = 3_000_000

app = FastAPI(title="Leaf Check")


def db() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.execute("create table if not exists checks(id text primary key, day text, label text, sure int, seen text, usd real, correct text)")
    return c


@app.post("/check")
async def check(id: str = Form(min_length=8, max_length=64), photo: UploadFile = File()) -> dict:
    """The phone makes the id, so a photo that is sent again after a lost answer is not paid for twice."""
    with closing(db()) as c, c:
        old = c.execute("select label, sure, seen from checks where id=?", (id,)).fetchone()
        spent = c.execute("select coalesce(sum(usd),0) from checks where day=?", (time.strftime("%F"),)).fetchone()[0]
    if old:
        return dict(id=id, label=old[0], sure=old[1], seen=old[2], ask_expert=old[1] < LIMIT, repeated=True)
    jpeg = await photo.read(MAX_BYTES + 1)
    if len(jpeg) > MAX_BYTES:
        raise HTTPException(413, "The photo is too large.")
    try:
        why = problem(jpeg)
    except (UnidentifiedImageError, OSError):
        raise HTTPException(415, "This file is not a photo.") from None
    if why:
        return dict(id=id, label=None, retake=why)
    if spent >= BUDGET:
        raise HTTPException(429, "Today's budget is used up. The photo stays on the phone and is sent tomorrow.")
    r = await run_in_threadpool(bench.check, jpeg, "v1", 500, MODEL)
    if r["label"] is None:
        raise HTTPException(502, "The answer could not be read. Try again.")
    with closing(db()) as c, c:
        c.execute("insert or ignore into checks(id, day, label, sure, seen, usd) values(?,?,?,?,?,?)",
                  (id, time.strftime("%F"), r["label"], r["sure"], r["seen"], r["usd"]))
    return dict(id=id, label=r["label"], sure=r["sure"], seen=r["seen"], ask_expert=r["sure"] < LIMIT)


@app.post("/correct")
def correct(id: str = Form(), label: str = Form(pattern="^(angular_leaf_spot|bean_rust|healthy)$")) -> dict:
    """An expert's answer. These become the labelled photos for the next evaluation."""
    with closing(db()) as c, c:
        if not c.execute("update checks set correct=? where id=?", (label, id)).rowcount:
            raise HTTPException(404, "No such check.")
    return {"ok": True}


app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
