"""
Browser tests: the real page in Chromium at phone and laptop sizes.

Needs the optional 'playwright' package and a Chromium browser:
    pip install playwright
    python -m playwright install chromium
These tests are skipped automatically when they are not installed.
"""

import glob
import io
import os
import socket
import threading
import time
from pathlib import Path

import pytest
from PIL import Image

playwright_api = pytest.importorskip("playwright.sync_api")

from app import create_app  # noqa: E402
from visionmate import network  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "samples"

PHONE = dict(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True,
             user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/130.0 Mobile Safari/537.36")
LAPTOP = dict(viewport={"width": 1366, "height": 768})

# Replace the browser's voice with a recorder, so we can check what would be spoken.
FAKE_SPEECH = """
window.__spoken = [];
window.SpeechSynthesisUtterance = function (text) { this.text = text; this.rate = 1; this.volume = 1; };
Object.defineProperty(window, 'speechSynthesis', { configurable: true, value: {
  speak: (u) => { if (u.text.trim()) window.__spoken.push(u.text); }, cancel: () => {},
  getVoices: () => [{ name: 'Test India', lang: 'en-IN', voiceURI: 'test-in' },
                    { name: 'Test US', lang: 'en-US', voiceURI: 'test-us' }],
  addEventListener: () => {} } });
"""


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def server():
    from waitress import create_server
    port = free_port()
    lan = network.lan_urls(port)
    instance = create_server(create_app(lan_urls=lan), host="0.0.0.0", port=port, threads=4)
    thread = threading.Thread(target=instance.run, daemon=True)
    thread.start()
    time.sleep(0.5)
    yield {"local": f"http://localhost:{port}", "lan": lan[0] if lan else None}
    instance.close()


@pytest.fixture(scope="module")
def browser():
    candidates = [os.environ.get("VISIONMATE_CHROMIUM")] + sorted(glob.glob("/opt/pw-browsers/chromium-*/chrome-linux/chrome"))
    with playwright_api.sync_playwright() as p:
        launched = None
        for path in [None] + [c for c in candidates if c]:
            try:
                launched = p.chromium.launch(executable_path=path, args=[
                    "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"])
                break
            except Exception:
                continue
        if launched is None:
            pytest.skip("Chromium for Playwright is not installed")
        yield launched
        launched.close()


def open_page(browser, url, device, speech=True, extra_script=""):
    context = browser.new_context(**device)
    if speech:
        context.add_init_script(FAKE_SPEECH)
    if extra_script:
        context.add_init_script(extra_script)
    page = context.new_page()
    # Switch on Playwright's file-chooser capture early. (Turning it on at the moment of the
    # click is a race inside Playwright and occasionally misses a very fast chooser.)
    page.on("filechooser", lambda chooser: None)
    page.problems = []
    page.on("console", lambda m: page.problems.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.goto(url)
    page.wait_for_selector("#server-status.ok", timeout=15000)
    return page


def wait_result(page, previous="", timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        text = page.inner_text("#result")
        if not page.is_visible("#busy") and text not in (previous, "Take a photo to begin.") \
                and not text.startswith("Analysing"):
            return text
        time.sleep(0.2)
    raise AssertionError("no result")


def take_photo(page, button, path):
    with page.expect_file_chooser() as chooser:
        page.click(button)
    chooser.value.set_files(str(path))


def test_phone_layout_and_accessibility(browser, server):
    page = open_page(browser, server["local"], PHONE)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390          # no sideways scrolling
    for button in page.query_selector_all("button.action"):
        box = button.bounding_box()
        assert box["height"] >= 100 and box["width"] >= 340                     # big, easy to tap
        assert button.get_attribute("aria-describedby")
    assert not page.is_visible(".action-hint .key")                             # keyboard tips hidden on phones
    assert page.get_attribute("#result", "aria-live") == "polite"
    assert page.problems == []
    page.context.close()


def test_describe_on_phone_speaks_and_draws(browser, server):
    page = open_page(browser, server["local"], PHONE)
    take_photo(page, "#btn-describe", SAMPLES / "street_dog_bicycle.png")
    text = wait_result(page)
    assert "dog on your left" in text
    spoken = page.evaluate("window.__spoken")
    assert "Analysing." in spoken and any("dog" in s for s in spoken)
    assert page.is_visible("#preview")
    assert page.evaluate("document.getElementById('preview').width") > 100
    assert len(page.query_selector_all("#details tr")) >= 3
    assert page.is_enabled("#btn-repeat")
    page.click("#btn-repeat")
    assert sum("dog" in s for s in page.evaluate("window.__spoken")) >= 2
    assert page.problems == []
    page.context.close()


def test_read_text_shows_lines(browser, server):
    page = open_page(browser, server["local"], PHONE)
    take_photo(page, "#btn-read", SAMPLES / "bus_sign.jpg")
    text = wait_result(page)
    assert text.startswith("I found 3 lines of text:")
    assert "Bus No. 21\nRailway Station\nvia Gandhi Nagar" in text
    page.context.close()


def test_colour_mode(browser, server):
    page = open_page(browser, server["local"], PHONE)
    take_photo(page, "#btn-color", SAMPLES / "blue_shirt.jpg")
    assert "blue" in wait_result(page)
    page.context.close()


def test_warning_is_listed_separately_and_spoken_first(browser, server):
    page = open_page(browser, server["local"], PHONE)
    take_photo(page, "#btn-read", SAMPLES / "too_dark.jpg")
    text = wait_result(page)
    assert not text.startswith("The photo is very dark")
    assert "very dark" in page.inner_text("#warnings")
    spoken = page.evaluate("window.__spoken")
    after_analysing = spoken[len(spoken) - 1 - spoken[::-1].index("Analysing.") + 1:]
    assert after_analysing[0].startswith("The photo is very dark")       # long answers are spoken in pieces
    page.context.close()


def test_wrong_file_gives_spoken_error(browser, server, tmp_path):
    note = tmp_path / "note.txt"
    note.write_text("not a photo")
    page = open_page(browser, server["local"], PHONE)
    take_photo(page, "#btn-read", note)
    text = wait_result(page)
    assert "JPG or PNG" in text
    assert page.evaluate("document.getElementById('result').classList.contains('error')")
    assert any("JPG or PNG" in s for s in page.evaluate("window.__spoken"))
    page.context.close()


def test_server_unreachable_message(browser, server):
    page = open_page(browser, server["local"], PHONE)
    page.route("**/api/analyze", lambda route: route.abort())
    take_photo(page, "#btn-describe", SAMPLES / "street_dog_bicycle.png")
    assert "Cannot reach VisionMate" in wait_result(page)
    page.context.close()


def test_big_phone_photo_is_shrunk_before_upload(browser, server, tmp_path):
    big = tmp_path / "big.jpg"
    Image.open(SAMPLES / "street_dog_bicycle.png").convert("RGB").resize((4000, 3000)).save(big, quality=95)
    page = open_page(browser, server["local"], PHONE)
    sizes = []
    page.on("request", lambda r: sizes.append(len(r.post_data_buffer or b"")) if r.url.endswith("/api/analyze") else None)
    take_photo(page, "#btn-describe", big)
    assert "dog" in wait_result(page)
    assert sizes and sizes[0] < big.stat().st_size / 2
    page.context.close()


def test_works_without_createImageBitmap(browser, server):
    """Older iPhones: falls back to a normal <img> to read the photo."""
    page = open_page(browser, server["local"], PHONE, extra_script="delete window.createImageBitmap;")
    take_photo(page, "#btn-describe", SAMPLES / "street_dog_bicycle.png")
    assert "dog" in wait_result(page)
    page.context.close()


def test_speech_can_be_switched_off_and_is_remembered(browser, server):
    page = open_page(browser, server["local"], LAPTOP)
    page.click("text=Settings")
    page.uncheck("#set-speech")
    page.reload()
    page.wait_for_selector("#server-status.ok")
    assert not page.is_checked("#set-speech")
    take_photo(page, "#btn-color", SAMPLES / "blue_shirt.jpg")
    wait_result(page)
    assert page.evaluate("window.__spoken") == []
    page.context.close()


def test_voice_prefers_indian_english(browser, server):
    page = open_page(browser, server["local"], LAPTOP)
    assert page.eval_on_selector("#set-voice", "el => el.value") == "test-in"
    page.context.close()


def test_laptop_keyboard_shortcuts(browser, server):
    page = open_page(browser, server["local"], LAPTOP)
    assert page.is_visible(".action-hint .key")
    with page.expect_file_chooser():
        page.keyboard.press("c")
    page.context.close()


def test_laptop_live_webcam(browser, server):
    page = open_page(browser, server["local"], LAPTOP)
    assert page.is_visible("#live-section")                          # localhost = secure = webcam allowed
    page.check("#live-toggle")
    for _ in range(50):                                               # wait for the fake webcam to start
        if page.evaluate("document.getElementById('live-video').videoWidth") > 0:
            break
        time.sleep(0.2)
    page.click("#btn-color")                                          # uses a webcam frame, no file chooser
    assert "The middle of the picture" in wait_result(page)
    page.uncheck("#live-toggle")
    page.context.close()


def test_laptop_shows_qr_for_phone(browser, server):
    if not server["lan"]:
        pytest.skip("this computer has no Wi-Fi address")
    page = open_page(browser, server["local"], LAPTOP)
    assert page.is_visible("#phone-qr")
    assert server["lan"] in page.inner_text("#phone-urls")
    assert page.evaluate("document.getElementById('phone-qr').naturalWidth") > 0
    page.context.close()


def test_phone_over_wifi_address(browser, server):
    """Opened with the Wi-Fi address (like a real phone): webcam mode hidden, camera button still works."""
    if not server["lan"]:
        pytest.skip("this computer has no Wi-Fi address")
    page = open_page(browser, server["lan"], PHONE)
    assert not page.is_visible("#live-section")                       # plain http on Wi-Fi is not "secure"
    assert page.get_attribute("#camera-input", "capture") == "environment"
    page.click("#phone-panel summary")
    assert "already using VisionMate" in page.inner_text("#phone-text")
    take_photo(page, "#btn-describe", SAMPLES / "street_dog_bicycle.png")
    assert "dog" in wait_result(page)
    assert page.problems == []
    page.context.close()


def test_no_outside_requests(browser, server):
    """Everything is served by VisionMate itself - works without internet."""
    page = open_page(browser, server["local"], PHONE, speech=False)
    origins = set()
    page.on("request", lambda r: origins.add(r.url.split("/")[2]))
    page.reload()
    page.wait_for_selector("#server-status.ok")
    assert origins <= {server["local"].split("/")[2]}
    page.context.close()


def test_png_screenshot_for_docs(browser, server, tmp_path):
    page = open_page(browser, server["local"], PHONE)
    data = page.screenshot(full_page=True)
    assert Image.open(io.BytesIO(data)).size[0] == 780
    page.context.close()
