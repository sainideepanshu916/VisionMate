"""The whole pipeline (assistant.analyze) and the web API (Flask)."""

import io
import json
import threading

import cv2
import numpy as np
import pytest

from app import create_app
from helpers import data_bytes, encode, like_a_photo, solid, text_image
from visionmate import assistant, config
from visionmate.imaging import ImageError

STREET = data_bytes("street_dog_bicycle.png")


# ------------------------------------------------------------- assistant
def test_describe_mode():
    result = assistant.analyze(STREET, "describe")
    assert result["mode"] == "describe"
    assert "dog on your left" in result["speech"] and "bicycle" in result["speech"]
    assert {"name", "confidence", "box", "direction", "distance"} <= set(result["objects"][0])
    json.dumps(result)                                         # must be valid JSON


def test_read_mode():
    photo = encode(like_a_photo(text_image(["Platform 3", "Trains to Delhi"]), angle=3))
    result = assistant.analyze(photo, "read")
    assert result["speech"] == "I found 2 lines of text. Platform 3. Trains to Delhi."
    assert result["text"]["full"] == "Platform 3\nTrains to Delhi"
    for line in result["text"]["lines"]:
        assert all(0 <= v <= 1 for v in line["box"])


def test_color_mode():
    result = assistant.analyze(encode(solid((200, 0, 0)), ".png"), "colour")      # British spelling works too
    assert result["mode"] == "color"
    assert result["speech"].startswith("The middle of the picture is red.")
    assert result["colors"][0]["name"] == "red"


def test_dark_photo_warns_first():
    dark = encode((cv2.imdecode(np.frombuffer(STREET, np.uint8), cv2.IMREAD_COLOR) * 0.1).astype(np.uint8))
    result = assistant.analyze(dark, "describe")
    assert result["speech"].startswith("The photo is very dark.")
    assert not result["message"].startswith("The photo is very dark.")      # screen shows it in the warnings list
    assert result["speech"].endswith(result["message"])


@pytest.mark.parametrize("mode", ["", None, "Describe", " READ ", "text", "scene"])
def test_mode_names_are_forgiving(mode):
    assert assistant.normalise_mode(mode) in assistant.MODES


def test_unknown_mode():
    with pytest.raises(ValueError):
        assistant.analyze(STREET, "dance")


def test_bad_image():
    with pytest.raises(ImageError):
        assistant.analyze(b"not a picture", "read")


def test_nothing_is_written_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assistant.analyze(STREET, "describe")
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------- API
@pytest.fixture
def client():
    app = create_app(lan_urls=["http://192.168.1.20:8000"])
    app.testing = True
    return app.test_client()


def post(client, data, mode="describe", name="photo.jpg"):
    return client.post("/api/analyze", data={"image": (io.BytesIO(data), name), "mode": mode},
                       content_type="multipart/form-data")


def test_home_page(client):
    response = client.get("/")
    assert response.status_code == 200 and b"VisionMate" in response.data
    assert "script-src 'self'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"


@pytest.mark.parametrize("path,kind", [("/static/app.js", "javascript"), ("/static/style.css", "css"),
                                       ("/manifest.webmanifest", "manifest"), ("/static/icon-192.png", "png"),
                                       ("/static/icon.svg", "svg")])
def test_static_files(client, path, kind):
    response = client.get(path)
    assert response.status_code == 200 and kind in response.content_type


def test_health(client):
    data = client.get("/api/health").get_json()
    assert data["status"] == "ok" and data["problems"] == []


def test_info_and_qr(client):
    assert client.get("/api/info").get_json()["lan_urls"] == ["http://192.168.1.20:8000"]
    qr = client.get("/api/qr.svg")
    assert qr.status_code == 200 and qr.content_type.startswith("image/svg+xml") and b"<svg" in qr.data


def test_qr_without_phone_access():
    app = create_app(lan_urls=[])
    assert app.test_client().get("/api/qr.svg").status_code == 404


def test_analyze_describe(client):
    response = post(client, STREET)
    assert response.status_code == 200
    assert "dog" in response.get_json()["speech"]
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("mode", ["read", "color"])
def test_analyze_other_modes(client, mode):
    assert post(client, encode(text_image(["Hello"])), mode).status_code == 200


def test_missing_photo(client):
    response = client.post("/api/analyze", data={"mode": "read"}, content_type="multipart/form-data")
    assert response.status_code == 400 and "No photo" in response.get_json()["error"]


def test_wrong_file_type(client):
    response = post(client, b"%PDF-1.4 fake", name="document.pdf")
    assert response.status_code == 400 and "JPG or PNG" in response.get_json()["error"]


def test_bad_mode(client):
    assert post(client, STREET, "dance").status_code == 400


def test_too_large_upload(client):
    big = b"\xff\xd8" + b"\x00" * ((config.MAX_UPLOAD_MB + 2) * 1024 * 1024)
    response = post(client, big)
    assert response.status_code == 413 and "too large" in response.get_json()["error"]


def test_unknown_api_route_is_json(client):
    response = client.get("/api/nothing-here")
    assert response.status_code == 404 and response.is_json


def test_wrong_method_is_json(client):
    response = client.get("/api/analyze")
    assert response.status_code == 405 and response.is_json


def test_unexpected_error_is_hidden(client, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("secret internal detail")
    monkeypatch.setattr(assistant, "analyze", broken)
    response = post(client, STREET)
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)


def test_several_phones_at_once(client):
    """Four simultaneous uploads (like four phones) must all succeed."""
    app = create_app()
    results = []

    def worker(mode):
        with app.test_client() as c:
            results.append(post(c, STREET, mode).status_code)

    threads = [threading.Thread(target=worker, args=(m,)) for m in ("describe", "read", "color", "describe")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == [200, 200, 200, 200]
