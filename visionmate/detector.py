"""
detector.py - Finds everyday objects (people, chairs, cars, bottles ... 80 types).

Model: YOLOX-S (a fast "You Only Look Once" style detector) trained on the
COCO dataset, in an 8-bit quantised version from the OpenCV Model Zoo.

How it works:
  1. "Letterbox" the photo into a 640 x 640 square (resize + grey padding),
     so the picture is not stretched.
  2. The network predicts 8,400 candidate boxes, each with an
     "objectness" score and 80 class scores.
  3. Keep confident boxes and remove duplicates with Non-Maximum Suppression.
  4. Convert box positions back to the original photo size.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from visionmate import config
from visionmate.labels import COCO_CLASSES, friendly_name
from visionmate.models import get_net

MODEL_FILE = "yolox_s_int8.onnx"
STRIDES = (8, 16, 32)


@dataclass
class Detection:
    name: str             # friendly spoken name, e.g. "mobile phone"
    coco_name: str        # original class name, e.g. "cell phone"
    confidence: float     # 0..1
    box: tuple            # (x, y, width, height) as fractions 0..1 of the photo size


def _make_grid(size):
    """Pre-compute cell positions and strides for the three output scales."""
    grids, strides = [], []
    for stride in STRIDES:
        cells = size // stride
        xs, ys = np.meshgrid(np.arange(cells), np.arange(cells))
        grids.append(np.stack((xs, ys), axis=2).reshape(-1, 2))
        strides.append(np.full((cells * cells, 1), stride))
    return np.concatenate(grids).astype(np.float32), np.concatenate(strides).astype(np.float32)


GRID, GRID_STRIDES = _make_grid(config.DETECTION_INPUT_SIZE)


def _letterbox(image, size):
    height, width = image.shape[:2]
    scale = min(size / height, size / width)
    resized = cv2.resize(image, (int(round(width * scale)), int(round(height * scale))),
                         interpolation=cv2.INTER_LINEAR)
    canvas = np.full((size, size, 3), 114, dtype=np.uint8)
    canvas[:resized.shape[0], :resized.shape[1]] = resized
    return canvas, scale


def detect_objects(image, min_confidence=None):
    """Return a list of Detection, most confident first."""
    min_confidence = config.DETECTION_MIN_CONFIDENCE if min_confidence is None else min_confidence
    size = config.DETECTION_INPUT_SIZE
    canvas, scale = _letterbox(image, size)
    blob = canvas.astype(np.float32).transpose(2, 0, 1)[np.newaxis]   # raw 0-255 BGR, CHW
    output = get_net(MODEL_FILE).run(blob)[0][0]                        # (8400, 85)

    centers = (output[:, :2] + GRID) * GRID_STRIDES
    sizes = np.exp(np.clip(output[:, 2:4], -10, 10)) * GRID_STRIDES    # clip avoids overflow warnings
    scores = output[:, 4:5] * output[:, 5:]
    class_ids = scores.argmax(axis=1)
    best = scores.max(axis=1)

    candidates = best >= min_confidence
    if not candidates.any():
        return []
    boxes = np.concatenate([centers - sizes / 2, sizes], axis=1)[candidates] / scale
    best, class_ids = best[candidates], class_ids[candidates]
    keep = cv2.dnn.NMSBoxesBatched(boxes.tolist(), best.tolist(), class_ids.tolist(),
                                   min_confidence, config.DETECTION_NMS_THRESHOLD)

    height, width = image.shape[:2]
    detections = []
    for index in np.array(keep, dtype=int).flatten():
        x, y, w, h = boxes[index]
        x0, y0 = max(0.0, x), max(0.0, y)
        x1, y1 = min(float(width), x + w), min(float(height), y + h)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        coco = COCO_CLASSES[int(class_ids[index])]
        detections.append(Detection(
            name=friendly_name(coco), coco_name=coco, confidence=round(float(best[index]), 3),
            box=(round(x0 / width, 4), round(y0 / height, 4),
                 round((x1 - x0) / width, 4), round((y1 - y0) / height, 4)),
        ))
    return sorted(detections, key=lambda d: d.confidence, reverse=True)
