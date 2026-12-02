"""
config.py - All settings and limits in one place.

Change numbers here instead of searching through the code.
"""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = PROJECT_DIR / "models"
STATIC_DIR = PROJECT_DIR / "static"

# ---------------------------------------------------------------------------
# Upload limits
# ---------------------------------------------------------------------------
MAX_UPLOAD_MB = 20                       # phone photos are usually 2-8 MB
MAX_IMAGE_PIXELS = 50_000_000            # refuse "decompression bomb" images (e.g. 20000 x 20000)
MIN_IMAGE_SIDE = 32                      # smaller images cannot contain anything useful

# Images are shrunk before processing - big photos are slow and do not help much.
MAX_SIDE_GENERAL = 1280                  # for object detection / colour
MAX_SIDE_OCR = 1600                      # text needs a little more detail

# ---------------------------------------------------------------------------
# Object detection (YOLOX-S, 80 everyday object types from the COCO dataset)
# ---------------------------------------------------------------------------
DETECTION_INPUT_SIZE = 640
DETECTION_MIN_CONFIDENCE = 0.40          # ignore guesses below 40 %
DETECTION_NMS_THRESHOLD = 0.45           # removes duplicate boxes for the same object
MAX_OBJECTS_SPOKEN = 6

# ---------------------------------------------------------------------------
# Text reading (PaddleOCR PP-OCRv4 models)
# ---------------------------------------------------------------------------
OCR_DET_MIN_SIDE = 736                   # small images are enlarged to at least this
OCR_DET_MAX_SIDE = 1600                  # ... and big ones limited to this (speed)
OCR_BINARY_THRESHOLD = 0.3
OCR_BOX_THRESHOLD = 0.5
OCR_UNCLIP_RATIO = 1.6
OCR_MAX_BOXES = 300
OCR_MIN_TEXT_CONFIDENCE = 0.5
OCR_REC_HEIGHT = 48
OCR_REC_MAX_WIDTH = 1600
OCR_MAX_CHARACTERS_SPOKEN = 1500
TEXT_CHECK_MAX_LINES = 4                 # 'describe' mode: lines read to confirm text is real

# ---------------------------------------------------------------------------
# Photo quality warnings
# ---------------------------------------------------------------------------
DARK_BRIGHTNESS = 40                     # average brightness 0-255
DIM_BRIGHTNESS = 65
BRIGHT_BRIGHTNESS = 235
BLUR_THRESHOLD = 40.0                    # variance of the Laplacian; lower = blurrier
MIN_CONTRAST_FOR_BLUR = 20.0             # plain surfaces (std. dev. below this) are not "blurry"

# ---------------------------------------------------------------------------
# Web server
# ---------------------------------------------------------------------------
DEFAULT_PORT = 8000
SERVER_THREADS = 4
