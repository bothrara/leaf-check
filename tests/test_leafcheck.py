import io
import threading
import time

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageFilter

from leafcheck import app as web
from leafcheck import bench
from leafcheck.data import load
from leafcheck.photo import problem, shrink
from leafcheck.prompts import references

GOOD = load("validation")[0].jpeg


def blurred() -> bytes:
    b = io.BytesIO()
    Image.open(io.BytesIO(GOOD)).filter(ImageFilter.GaussianBlur(4)).save(b, "JPEG")
    return b.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(web, "DB", tmp_path / "t.db")
    monkeypatch.setattr(bench, "check", lambda *a: calls.append(a) or dict(label="healthy", sure=90, seen="green", usd=0.4))
    c = TestClient(web.app)
    c.calls = calls
    return c


def send(c, id, jpeg=GOOD):
    return c.post("/check", data={"id": id}, files={"photo": ("a.jpg", jpeg, "image/jpeg")})


def test_same_photo_twice_is_paid_once(client):
    assert send(client, "photo-001").json()["label"] == "healthy"
    assert send(client, "photo-001").json()["repeated"]
    assert len(client.calls) == 1


def test_unsure_answer_goes_to_an_expert(client, monkeypatch):
    assert not send(client, "photo-020").json()["ask_expert"]
    monkeypatch.setattr(bench, "check", lambda *a: dict(label="bean_rust", sure=60, seen="specks", usd=0.01))
    assert send(client, "photo-021").json()["ask_expert"]
    assert send(client, "photo-021").json()["ask_expert"]


def test_blurred_photo_costs_nothing(client):
    assert "Blurred" in send(client, "photo-002", blurred()).json()["retake"]
    assert not client.calls


def test_budget_stops_new_checks_but_not_old_answers(client):
    codes = [send(client, f"photo-10{k}").status_code for k in range(4)]
    assert codes == [200, 200, 200, 429]
    assert send(client, "photo-100").status_code == 200


def test_not_a_photo(client):
    assert send(client, "photo-003", b"hello").status_code == 415


def test_correction_needs_a_known_check_and_label(client):
    send(client, "photo-004")
    assert client.post("/correct", data={"id": "photo-004", "label": "bean_rust"}).status_code == 200
    assert client.post("/correct", data={"id": "nope", "label": "bean_rust"}).status_code == 404
    assert client.post("/correct", data={"id": "photo-004", "label": "mango"}).status_code == 422


def test_reading_answers():
    assert bench.parse('Sure: {"seen": "dots", "label": "bean_rust", "sure": 80}')["label"] == "bean_rust"
    assert bench.parse('{"label": "mango"}')["label"] is None
    assert bench.parse("no idea")["label"] is None


def test_references_come_from_training_photos_only():
    assert all(p.id.startswith("train") for p in references(3))


def test_shrink_and_good_photo():
    assert max(Image.open(io.BytesIO(shrink(GOOD, 200))).size) == 200
    assert problem(GOOD) is None


def test_phone_without_network_keeps_the_photo_and_sends_it_later(client, tmp_path):
    uvicorn = pytest.importorskip("uvicorn")
    pw = pytest.importorskip("playwright.sync_api")
    server = uvicorn.Server(uvicorn.Config(web.app, port=8791, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    (tmp_path / "leaf.jpg").write_bytes(GOOD)
    with pw.sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 780})
        page = ctx.new_page()
        page.goto("http://localhost:8791/")
        page.evaluate("navigator.serviceWorker.ready")
        page.reload()
        ctx.set_offline(True)
        page.set_input_files("#cam", tmp_path / "leaf.jpg")
        page.get_by_text("1 photo is waiting").wait_for()
        page.reload()  # the page still opens, and the photo is still there
        page.get_by_text("1 photo is waiting").wait_for()
        assert not client.calls
        ctx.set_offline(False)
        page.locator("b", has_text="Healthy").wait_for()
        
        browser.close()
    server.should_exit = True
    assert len(client.calls) == 1
