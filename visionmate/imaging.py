"""
imaging.py - Safely turns uploaded bytes into an image the models can use.

Things that go wrong with real phone photos, and how they are handled here:
  * Sideways photos: phones store "rotate me" in EXIF data -> ImageOps.exif_transpose
  * Huge photos (4000 x 3000) are slow  -> shrunk before processing
  * "Decompression bombs" (tiny file, gigantic image) -> refused
  * Transparent PNGs, grey-scale and CMYK JPEGs -> converted to normal RGB
  * Files that are not images (or iPhone HEIC photos) -> friendly error message
"""

import io
import warnings

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from visionmate import config


class ImageError(ValueError):
    """The upload is not a usable image. The message is safe to show to the user."""


def load_image(data):
    """
    Bytes of a JPEG/PNG/WebP/BMP file -> OpenCV image (numpy array, BGR colour order).
    Raises ImageError with a friendly message for anything unusable.
    """
    if not data:
        raise ImageError("No photo was received. Please take the photo again.")
    if len(data) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise ImageError(f"The photo is too large (max {config.MAX_UPLOAD_MB} MB).")

    Image.MAX_IMAGE_PIXELS = config.MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as picture:
                if picture.format not in ("JPEG", "PNG", "WEBP", "BMP", "MPO", "GIF"):
                    raise ImageError("Please send a JPG or PNG photo.")
                picture.load()
                picture = ImageOps.exif_transpose(picture)    # fix sideways phone photos
                picture = _to_rgb(picture)
    except ImageError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ImageError("The image is too large to process.") from None
    except UnidentifiedImageError:
        raise ImageError("This file is not a photo VisionMate can read. Please send a JPG or "
                         "PNG photo (on iPhone: Settings > Camera > Formats > Most Compatible).") from None
    except (OSError, ValueError, SyntaxError):
        raise ImageError("The photo file seems to be damaged. Please take it again.") from None

    width, height = picture.size
    if min(width, height) < config.MIN_IMAGE_SIDE:
        raise ImageError("The photo is too small. Please take a bigger photo.")

    rgb = np.asarray(picture, dtype=np.uint8)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def _to_rgb(picture):
    """Any mode (RGBA, P, L, CMYK, I;16 ...) -> RGB. Transparent areas become white."""
    if picture.mode == "RGB":
        return picture
    if picture.mode in ("RGBA", "LA") or (picture.mode == "P" and "transparency" in picture.info):
        picture = picture.convert("RGBA")
        background = Image.new("RGB", picture.size, (255, 255, 255))
        background.paste(picture, mask=picture.getchannel("A"))
        return background
    if picture.mode.startswith("I;16") or picture.mode == "I":
        # 16-bit grey images: scale down to 8-bit first
        array = np.asarray(picture, dtype=np.float64)
        top = array.max() or 1.0
        picture = Image.fromarray((array / top * 255).astype(np.uint8), mode="L")
    return picture.convert("RGB")


def shrink(image, max_side):
    """Make the longest side at most max_side pixels. Returns (image, scale)."""
    height, width = image.shape[:2]
    longest = max(height, width)
    if longest <= max_side:
        return image, 1.0
    scale = max_side / longest
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA), scale
