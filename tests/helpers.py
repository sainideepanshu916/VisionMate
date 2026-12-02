"""Helpers that create test photos with known content (works on any OS - uses Pillow's built-in font)."""

import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DATA = Path(__file__).resolve().parent / "data"


def data_bytes(name):
    return (DATA / name).read_bytes()


def text_image(lines, size=44, width=1200, background=(245, 242, 235), ink=(25, 25, 30)):
    """A clean 'page' with the given lines of text, as an OpenCV (BGR) image."""
    font = ImageFont.load_default(size=size)
    height = 80 + int(len(lines) * size * 1.7)
    page = Image.new("RGB", (width, height), background)
    draw = ImageDraw.Draw(page)
    for i, line in enumerate(lines):
        draw.text((50, 40 + i * size * 1.7), line, font=font, fill=ink)
    return cv2.cvtColor(np.array(page), cv2.COLOR_RGB2BGR)


def like_a_photo(image, angle=0.0, blur=0.0, noise=0.0, brightness=1.0, seed=0):
    """Add the things real phone photos have: tilt, blur, noise, dim light, a table around the page."""
    rng = np.random.default_rng(seed)
    h, w = image.shape[:2]
    canvas = np.full((int(h * 1.4), int(w * 1.3), 3), (90, 110, 120), np.uint8)
    y0, x0 = (canvas.shape[0] - h) // 2, (canvas.shape[1] - w) // 2
    canvas[y0:y0 + h, x0:x0 + w] = image
    H, W = canvas.shape[:2]
    if angle:
        matrix = cv2.getRotationMatrix2D((W / 2, H / 2), angle, 1.0)
        canvas = cv2.warpAffine(canvas, matrix, (W, H), borderValue=(90, 110, 120))
    if blur:
        canvas = cv2.GaussianBlur(canvas, (0, 0), blur)
    canvas = canvas.astype(np.float32) * brightness + rng.normal(0, noise, canvas.shape)
    return np.clip(canvas, 0, 255).astype(np.uint8)


def encode(image, ext=".jpg"):
    ok, buffer = cv2.imencode(ext, image)
    assert ok
    return buffer.tobytes()


def solid(rgb, size=(400, 300)):
    image = np.zeros((size[1], size[0], 3), np.uint8)
    image[:] = rgb[::-1]
    return image


def pil_bytes(picture, fmt="JPEG", **save_args):
    out = io.BytesIO()
    picture.save(out, format=fmt, **save_args)
    return out.getvalue()


def char_error_rate(reference, hypothesis):
    """Levenshtein distance / length (0 = perfect)."""
    ref, hyp = reference, hypothesis
    previous = list(range(len(hyp) + 1))
    for i, rc in enumerate(ref, 1):
        current = [i]
        for j, hc in enumerate(hyp, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (rc != hc)))
        previous = current
    return previous[-1] / max(1, len(ref))
