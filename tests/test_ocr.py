"""Text reading on clean pages and on photo-like pages (tilt, blur, noise, dim, upside down)."""

import numpy as np
import pytest

from helpers import char_error_rate, like_a_photo, text_image
from visionmate import ocr

LABEL = [
    "Paracetamol Tablets IP 500 mg",
    "Take 1 tablet every 6 hours.",
    "Do not exceed 4 tablets in 24 hours.",
    "Batch No: PCM2026A Exp: 09/2028",
]
REFERENCE = "\n".join(LABEL)


def read(image):
    return "\n".join(line.text for line in ocr.read_text(image))


def test_clean_page():
    assert char_error_rate(REFERENCE, read(text_image(LABEL))) < 0.03


@pytest.mark.parametrize("effects", [
    dict(angle=4),
    dict(angle=-6),
    dict(blur=1.2),
    dict(noise=12, brightness=0.55),
    dict(angle=180),                                  # phone held upside down
    dict(angle=-3, blur=0.8, noise=8, brightness=0.8),
])
def test_photo_like_pages(effects):
    hypothesis = read(like_a_photo(text_image(LABEL), **effects))
    assert char_error_rate(REFERENCE, hypothesis) < 0.05, hypothesis


def test_reading_order_is_top_to_bottom():
    lines = ocr.read_text(like_a_photo(text_image(["First line", "Second line", "Third line"]), angle=5))
    assert [line.text for line in lines] == ["First line", "Second line", "Third line"]


def test_upside_down_page_keeps_reading_order():
    lines = ocr.read_text(like_a_photo(text_image(["Alpha one", "Bravo two", "Charlie three"]), angle=180))
    assert [line.text for line in lines] == ["Alpha one", "Bravo two", "Charlie three"]


def test_light_text_on_dark_background():
    image = text_image(["Bus No. 21", "Railway Station"], size=60, background=(20, 70, 160), ink=(255, 255, 255))
    assert char_error_rate("Bus No. 21\nRailway Station", read(image)) < 0.05


def test_two_columns_on_one_line_are_joined_left_to_right():
    left = text_image(["Price"], width=500)
    right = text_image(["Rs 120"], width=500)
    lines = ocr.read_text(np.hstack([left, right]))
    assert len(lines) == 1 and lines[0].text.replace(" ", "") == "PriceRs120"


@pytest.mark.parametrize("image", [
    np.full((500, 700, 3), 255, np.uint8),
    np.full((500, 700, 3), 0, np.uint8),
    np.random.default_rng(0).integers(0, 256, (400, 400, 3), dtype=np.uint8),
])
def test_no_text_gives_no_lines(image):
    assert ocr.read_text(image) == []


def test_only_english_characters_are_produced():
    for line in ocr.read_text(like_a_photo(text_image(LABEL), blur=2.0, noise=20)):
        assert all(ch.isascii() or ch == "°" for ch in line.text)


def test_boxes_are_inside_the_image():
    image = like_a_photo(text_image(LABEL), angle=8)
    height, width = image.shape[:2]
    for line in ocr.read_text(image):
        for x, y in line.box:
            assert 0 <= x <= width and 0 <= y <= height
        assert 0 <= line.confidence <= 1


def test_ctc_decoding_rules():
    characters, allowed = ocr._get_decoder()
    a, b = characters.index("A"), characters.index("B")
    steps = np.zeros((7, len(characters)), np.float32)
    for row, index in enumerate([a, a, 0, a, b, b, 0]):   # "AA_ABB_" -> "AAB"
        steps[row, index] = 1.0
    text, confidence = ocr._ctc_decode(steps)
    assert text == "AAB" and confidence == pytest.approx(1.0)


def test_text_preview_for_describe_mode():
    count, preview = ocr.find_text_preview(text_image(["EXIT", "Platform 3 this way"], size=60))
    assert count == 2 and preview
    assert ocr.find_text_preview(np.full((400, 400, 3), 128, np.uint8)) == (0, "")
