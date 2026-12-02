"""
models.py - Loads the AI model files once and runs them safely.

Why a lock?  One OpenCV network object must not be used by two requests at
the same moment (the web server handles several phones in parallel threads).
Each model therefore has its own lock: requests take turns, nothing crashes.

Why checksums?  If a model file is missing or was damaged while copying, we
want a clear message ("model file is damaged") instead of a strange OpenCV
error deep inside a request.
"""

import hashlib
import threading

import cv2

from visionmate.config import MODELS_DIR

# file name -> (SHA-256 checksum, what it is)
MODEL_FILES = {
    "yolox_s_int8.onnx": (
        "dcaae0aaa2fea4167f89235ee340eb869d3707b25712218d4c7ce921ac90e2ba",
        "YOLOX-S object detector (80 object types), int8 - OpenCV Zoo, Apache-2.0",
    ),
    "ppocr_v4_det.onnx": (
        "d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9",
        "PP-OCRv4 text detector - PaddleOCR, Apache-2.0",
    ),
    "ppocr_v4_rec.onnx": (
        "48fc40f24f6d2a207a2b1091d3437eb3cc3eb6b676dc3ef9c37384005483683b",
        "PP-OCRv4 text recogniser - PaddleOCR, Apache-2.0",
    ),
    "ppocr_cls.onnx": (
        "e47acedf663230f8863ff1ab0e64dd2d82b838fceb5957146dab185a89d6215c",
        "Text direction classifier (upright / upside-down) - PaddleOCR, Apache-2.0",
    ),
    "ppocr_keys.txt": (
        "a1c84d9bdb9ab29043c58896224d32941783eb821629618416dcb08f12886492",
        "Character list for the text recogniser - PaddleOCR, Apache-2.0",
    ),
}

MIN_OPENCV_MAJOR = 5      # OpenCV 4.x cannot run the PP-OCRv4 recogniser


class ModelError(RuntimeError):
    """A model file is missing, damaged or cannot be loaded."""


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def check_model_files(verify_checksums=True):
    """
    Return a list of problems (empty list = everything is fine).
    Checking all checksums takes about 0.2 seconds.
    """
    problems = []
    major = int(cv2.__version__.split(".")[0])
    if major < MIN_OPENCV_MAJOR:
        problems.append(f"OpenCV {cv2.__version__} is too old - version 5 or newer is needed. "
                        "Run: pip install -r requirements.txt")
    for name, (expected, _) in MODEL_FILES.items():
        path = MODELS_DIR / name
        if not path.is_file():
            problems.append(f"Missing model file: models/{name}")
        elif verify_checksums and sha256_of(path) != expected:
            problems.append(f"Model file is damaged or different: models/{name} "
                            "(copy it again from the original VisionMate zip)")
    return problems


class LockedNet:
    """An OpenCV DNN network that can be shared safely between threads."""

    def __init__(self, filename):
        path = MODELS_DIR / filename
        if not path.is_file():
            raise ModelError(f"Missing model file: models/{filename}")
        try:
            self.net = cv2.dnn.readNet(str(path))
        except cv2.error as error:
            raise ModelError(f"Could not load models/{filename}: {error}") from None
        self.output_names = list(self.net.getUnconnectedOutLayersNames())
        self.lock = threading.Lock()
        self.name = filename

    def run(self, blob):
        """Run the network on one input blob and return a list of output arrays."""
        with self.lock:
            self.net.setInput(blob)
            outputs = self.net.forward(self.output_names)
        # copy so the next request cannot overwrite the numbers we are still using
        return [output.copy() for output in outputs]


_cache = {}
_cache_lock = threading.Lock()


def get_net(filename):
    """Load a model the first time it is needed, then reuse it."""
    with _cache_lock:
        if filename not in _cache:
            _cache[filename] = LockedNet(filename)
        return _cache[filename]


def load_character_list():
    path = MODELS_DIR / "ppocr_keys.txt"
    if not path.is_file():
        raise ModelError("Missing model file: models/ppocr_keys.txt")
    with open(path, encoding="utf-8") as file:
        return [line.rstrip("\n") for line in file]
