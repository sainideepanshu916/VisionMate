"""Uploads from real phones: rotation, odd formats, huge or broken files."""

import numpy as np
import pytest
from PIL import Image

from helpers import pil_bytes
from visionmate import config
from visionmate.imaging import ImageError, load_image, shrink


def test_normal_jpeg():
    image = load_image(pil_bytes(Image.new("RGB", (640, 480), (200, 10, 10))))
    assert image.shape == (480, 640, 3)
    blue, green, red = (int(v) for v in image[0, 0])                   # OpenCV uses BGR order
    assert abs(blue - 10) <= 4 and abs(green - 10) <= 4 and abs(red - 200) <= 4


def test_phone_rotation_exif_is_applied():
    """Phones save portrait photos sideways + an EXIF 'rotate' flag."""
    picture = Image.new("RGB", (400, 300), (0, 0, 0))
    picture.paste((255, 255, 255), (0, 0, 200, 300))            # left half white
    exif = picture.getexif()
    exif[0x0112] = 6                                             # orientation: rotate 90 degrees
    image = load_image(pil_bytes(picture, exif=exif.tobytes()))
    assert image.shape[:2] == (400, 300)                         # now portrait
    assert image[10, 150].mean() > 200 and image[390, 150].mean() < 50   # white part moved to the top


@pytest.mark.parametrize("mode", ["RGBA", "LA", "L", "P", "CMYK", "I;16"])
def test_unusual_colour_modes_become_rgb(mode):
    picture = Image.new("RGB", (100, 80), (30, 120, 220)).convert(mode)
    fmt = "JPEG" if mode in ("L", "CMYK") else "PNG"
    image = load_image(pil_bytes(picture, fmt))
    assert image.shape == (80, 100, 3) and image.dtype == np.uint8


def test_transparent_png_gets_white_background():
    picture = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    assert load_image(pil_bytes(picture, "PNG"))[50, 50].tolist() == [255, 255, 255]


@pytest.mark.parametrize("fmt", ["WEBP", "BMP", "GIF"])
def test_other_formats(fmt):
    picture = Image.new("RGB", (120, 90), (10, 200, 10))
    assert load_image(pil_bytes(picture, fmt)).shape == (90, 120, 3)


@pytest.mark.parametrize("data", [b"", b"hello, this is text", b"\x89PNG\r\n\x1a\n" + b"\x00" * 50,
                                  b"\x00\x00\x00\x18ftypheic" + b"\x00" * 100])
def test_not_an_image(data):
    with pytest.raises(ImageError):
        load_image(data)


def test_truncated_jpeg():
    data = pil_bytes(Image.new("RGB", (800, 600), (1, 2, 3)))
    with pytest.raises(ImageError):
        load_image(data[: len(data) // 3])


def test_tiny_image_refused():
    with pytest.raises(ImageError, match="too small"):
        load_image(pil_bytes(Image.new("RGB", (20, 20))))


def test_decompression_bomb_refused(monkeypatch):
    monkeypatch.setattr(config, "MAX_IMAGE_PIXELS", 1000 * 1000)
    data = pil_bytes(Image.new("L", (3000, 3000)), "PNG")          # compresses to a few KB
    with pytest.raises(ImageError, match="too large"):
        load_image(data)


def test_too_many_bytes_refused(monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 0.001)
    with pytest.raises(ImageError, match="too large"):
        load_image(pil_bytes(Image.new("RGB", (500, 500))))


def test_shrink_keeps_aspect_ratio():
    image = np.zeros((3000, 4000, 3), np.uint8)
    small, scale = shrink(image, 1000)
    assert small.shape == (750, 1000, 3) and scale == 0.25
    same, scale = shrink(small, 2000)
    assert same is small and scale == 1.0


def test_big_phone_photo_is_handled():
    """A 12-megapixel photo must load and shrink without trouble."""
    data = pil_bytes(Image.new("RGB", (4032, 3024), (120, 130, 140)), quality=85)
    image = load_image(data)
    assert image.shape == (3024, 4032, 3)
    assert max(shrink(image, config.MAX_SIDE_GENERAL)[0].shape) == config.MAX_SIDE_GENERAL


def test_pillow_limit_is_set_by_us():
    load_image(pil_bytes(Image.new("RGB", (100, 100))))
    assert Image.MAX_IMAGE_PIXELS == config.MAX_IMAGE_PIXELS
