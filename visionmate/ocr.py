"""
ocr.py - Reads printed text in a photo (OCR = Optical Character Recognition).

It uses three small deep-learning models from the PaddleOCR project (PP-OCRv4):

  1. DETECT   - a "DB" network marks every pixel that looks like text.
                We turn those pixels into boxes around each line of text.
  2. ROTATE   - a tiny classifier checks if a cut-out line is upside down.
  3. RECOGNISE- a CRNN-style network reads the characters in each line.
                Its output is decoded with "CTC" (remove repeats + blanks).

Finally the lines are put in reading order (top to bottom, left to right).

The recogniser knows 6,623 characters (mostly Chinese). Because VisionMate reads
English, we only allow normal English letters, digits and punctuation when
decoding - this stops it from "seeing" Chinese characters in blurry English text.
"""

import math
from dataclasses import dataclass

import cv2
import numpy as np

from visionmate import config
from visionmate.models import get_net, load_character_list

DET_MODEL = "ppocr_v4_det.onnx"
REC_MODEL = "ppocr_v4_rec.onnx"
CLS_MODEL = "ppocr_cls.onnx"

REC_MIN_WIDTH = 320          # the recogniser was trained on lines padded to >= 320 px
REC_BATCH_SIZE = 6
CLS_SIZE = (192, 48)         # (width, height)
EXTRA_ALLOWED_CHARACTERS = "°"


@dataclass
class TextLine:
    text: str
    confidence: float
    box: list                 # four [x, y] corners in the original image


# ---------------------------------------------------------------------------
# Character list + "English only" mask (built once)
# ---------------------------------------------------------------------------
_decoder = None


def _get_decoder():
    """Return (characters, allowed_indices). Index 0 = CTC blank, last = space."""
    global _decoder
    if _decoder is None:
        characters = ["<blank>"] + load_character_list() + [" "]
        allowed = [0] + [i for i, ch in enumerate(characters)
                         if i > 0 and ((ch.isascii() and ch.isprintable()) or ch in EXTRA_ALLOWED_CHARACTERS)]
        _decoder = (characters, np.array(allowed))
    return _decoder


# ---------------------------------------------------------------------------
# Step 1: text detection
# ---------------------------------------------------------------------------
def _resize_for_detection(image):
    """Resize so both sides are multiples of 32 (the network needs this)."""
    height, width = image.shape[:2]
    ratio = 1.0
    if min(height, width) < config.OCR_DET_MIN_SIDE:
        ratio = config.OCR_DET_MIN_SIDE / min(height, width)
    if max(height, width) * ratio > config.OCR_DET_MAX_SIDE:
        ratio = config.OCR_DET_MAX_SIDE / max(height, width)
    new_h = max(32, int(round(height * ratio / 32)) * 32)
    new_w = max(32, int(round(width * ratio / 32)) * 32)
    resized = cv2.resize(image, (new_w, new_h))
    return resized, new_h / height, new_w / width


def _order_corners(points):
    """Return the 4 corners as [top-left, top-right, bottom-right, bottom-left]."""
    points = sorted(points.tolist(), key=lambda p: p[0])
    left = sorted(points[:2], key=lambda p: p[1])
    right = sorted(points[2:], key=lambda p: p[1])
    return np.array([left[0], right[0], right[1], left[1]], dtype=np.float32)


def _box_score(probability_map, box):
    """Average 'text probability' inside the box (used to drop weak boxes)."""
    height, width = probability_map.shape
    xs, ys = box[:, 0], box[:, 1]
    x_min, x_max = int(np.clip(np.floor(xs.min()), 0, width - 1)), int(np.clip(np.ceil(xs.max()), 0, width - 1))
    y_min, y_max = int(np.clip(np.floor(ys.min()), 0, height - 1)), int(np.clip(np.ceil(ys.max()), 0, height - 1))
    mask = np.zeros((y_max - y_min + 1, x_max - x_min + 1), dtype=np.uint8)
    shifted = (box - [x_min, y_min]).astype(np.int32)
    cv2.fillPoly(mask, [shifted], 1)
    return cv2.mean(probability_map[y_min:y_max + 1, x_min:x_max + 1], mask)[0]


def detect_text_boxes(image):
    """Return a list of 4-corner boxes (float32 arrays) around text lines."""
    resized, ratio_h, ratio_w = _resize_for_detection(image)
    # (pixel / 255 - 0.5) / 0.5  ->  scale 1/127.5 after subtracting 127.5
    blob = cv2.dnn.blobFromImage(resized, scalefactor=1 / 127.5, mean=(127.5, 127.5, 127.5))
    probability_map = get_net(DET_MODEL).run(blob)[0][0, 0]

    bitmap = (probability_map > config.OCR_BINARY_THRESHOLD).astype(np.uint8) * 255
    bitmap = cv2.dilate(bitmap, np.ones((2, 2), np.uint8))
    contours, _ = cv2.findContours(bitmap, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

    height, width = image.shape[:2]
    boxes = []
    for contour in contours[: config.OCR_MAX_BOXES * 3]:
        center, (box_w, box_h), angle = cv2.minAreaRect(contour)
        if min(box_w, box_h) < 3:
            continue
        if _box_score(probability_map, cv2.boxPoints((center, (box_w, box_h), angle))) < config.OCR_BOX_THRESHOLD:
            continue
        # "Unclip": the network marks a slightly shrunken text area, so grow the box back.
        distance = (box_w * box_h) * config.OCR_UNCLIP_RATIO / (2 * (box_w + box_h))
        grown = (center, (box_w + 2 * distance, box_h + 2 * distance), angle)
        if min(grown[1]) < 5:
            continue
        box = cv2.boxPoints(grown)
        box[:, 0] = np.clip(box[:, 0] / ratio_w, 0, width - 1)
        box[:, 1] = np.clip(box[:, 1] / ratio_h, 0, height - 1)
        box = _order_corners(box)
        if np.linalg.norm(box[0] - box[1]) <= 3 or np.linalg.norm(box[0] - box[3]) <= 3:
            continue
        boxes.append(box)
        if len(boxes) >= config.OCR_MAX_BOXES:
            break
    return boxes


# ---------------------------------------------------------------------------
# Step 2: cut out each line (straightened) and fix upside-down lines
# ---------------------------------------------------------------------------
def _crop_line(image, box):
    width = int(max(np.linalg.norm(box[0] - box[1]), np.linalg.norm(box[2] - box[3])))
    height = int(max(np.linalg.norm(box[0] - box[3]), np.linalg.norm(box[1] - box[2])))
    width, height = max(width, 1), max(height, 1)
    target = np.array([[0, 0], [width, 0], [width, height], [0, height]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(box.astype(np.float32), target)
    crop = cv2.warpPerspective(image, matrix, (width, height),
                               borderMode=cv2.BORDER_REPLICATE, flags=cv2.INTER_CUBIC)
    if height / width >= 1.5:          # tall and thin = vertical text, turn it sideways
        crop = np.ascontiguousarray(np.rot90(crop))
    return crop


def _normalise(image, size):
    """Resize keeping the aspect ratio, scale to -1..1, pad on the right."""
    target_w, target_h = size
    height, width = image.shape[:2]
    new_w = min(target_w, max(1, int(math.ceil(target_h * width / height))))
    resized = cv2.resize(image, (new_w, target_h)).astype(np.float32)
    resized = (resized / 255.0 - 0.5) / 0.5
    padded = np.zeros((target_h, target_w, 3), dtype=np.float32)
    padded[:, :new_w] = resized
    return padded.transpose(2, 0, 1)          # HWC -> CHW


def _fix_upside_down(crops):
    """Turn upside-down lines the right way up. Returns (crops, number_flipped)."""
    if not crops:
        return crops, 0
    fixed, flipped = [], 0
    for start in range(0, len(crops), 32):
        part = crops[start:start + 32]
        batch = np.stack([_normalise(crop, CLS_SIZE) for crop in part])
        probabilities = get_net(CLS_MODEL).run(batch)[0]
        for crop, (p_up, p_down) in zip(part, probabilities):
            if p_down > p_up and p_down > 0.9:
                crop = cv2.rotate(crop, cv2.ROTATE_180)
                flipped += 1
            fixed.append(crop)
    return fixed, flipped


# ---------------------------------------------------------------------------
# Step 3: recognise characters + CTC decoding
# ---------------------------------------------------------------------------
def _ctc_decode(probabilities):
    """(time_steps, classes) -> (text, confidence), English characters only."""
    characters, allowed = _get_decoder()
    space_index = len(characters) - 1
    limited = probabilities[:, allowed]
    best = limited.argmax(axis=1)
    best_prob = limited.max(axis=1)
    emitted = []                                       # (time step, character, probability)
    previous = -1
    for step, index in enumerate(best):
        if index != previous and index != 0:          # 0 = blank
            emitted.append((step, characters[allowed[index]], best_prob[step]))
        previous = index
    text = _add_missing_spaces(emitted, probabilities[:, space_index])
    joined = " ".join(text.split())                    # tidy spaces
    scores = [p for _, ch, p in emitted]
    return joined, float(np.mean(scores)) if scores else 0.0


def _add_missing_spaces(emitted, space_probability):
    """
    The recogniser sometimes joins words ("PARACETAMOLTABLETS"). Between two
    letters we add a space when the model was fairly unsure ("space" had some
    probability) or when the letters are much further apart than usual.
    """
    gaps = [b[0] - a[0] for a, b in zip(emitted, emitted[1:]) if a[1] != " " and b[1] != " "]
    typical_gap = float(np.median(gaps)) if len(gaps) >= 3 else None
    out = []
    for i, (step, char, _) in enumerate(emitted):
        out.append(char)
        if i + 1 >= len(emitted):
            break
        next_step, next_char, _ = emitted[i + 1]
        if char == " " or next_char == " ":
            continue
        between = space_probability[step + 1:next_step]
        chance = float(between.max()) if len(between) else 0.0
        wide = typical_gap is not None and (next_step - step) >= 1.35 * typical_gap
        if chance >= 0.25 or (wide and chance >= 0.05):
            out.append(" ")
    return "".join(out)


def recognise(crops):
    """Read each cropped line. Returns a list of (text, confidence)."""
    results = [("", 0.0)] * len(crops)
    if not crops:
        return results
    height = config.OCR_REC_HEIGHT
    ratios = [crop.shape[1] / crop.shape[0] for crop in crops]
    order = np.argsort(ratios)             # similar widths together = less padding
    for start in range(0, len(crops), REC_BATCH_SIZE):
        indices = order[start:start + REC_BATCH_SIZE]
        widest = max(ratios[i] for i in indices)
        width = int(min(config.OCR_REC_MAX_WIDTH, max(REC_MIN_WIDTH, math.ceil(height * widest))))
        batch = np.stack([_normalise(crops[i], (width, height)) for i in indices])
        output = get_net(REC_MODEL).run(batch)[0]
        for row, i in enumerate(indices):
            results[i] = _ctc_decode(output[row])
    return results


# ---------------------------------------------------------------------------
# Reading order
# ---------------------------------------------------------------------------
def _text_angle(items):
    """Typical slope of the text lines (radians). Lets us read tilted photos in order."""
    angles = [math.atan2(it.box[1][1] - it.box[0][1], it.box[1][0] - it.box[0][0])
              for it in items if np.linalg.norm(it.box[1] - it.box[0]) > np.linalg.norm(it.box[3] - it.box[0])]
    return float(np.median(angles)) if angles else 0.0


def _group_into_lines(items):
    """
    Join pieces that sit on the same line, then sort lines top to bottom.
    Positions are measured along the direction of the text, so a tilted photo
    is still read line by line (not everything merged into one line).
    """
    angle = _text_angle(items)
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    def along(item):            # (position along the line, position across lines, line height)
        cx, cy = item.box.mean(axis=0)
        height = (np.linalg.norm(item.box[3] - item.box[0]) + np.linalg.norm(item.box[2] - item.box[1])) / 2
        return cx * cos_a + cy * sin_a, -cx * sin_a + cy * cos_a, height

    lines = []
    for item in sorted(items, key=lambda it: along(it)[1]):
        x, y, height = along(item)
        for line in lines:
            if abs(y - line["y"]) < 0.5 * min(height, line["height"]):
                line["items"].append(item)
                break
        else:
            lines.append({"items": [item], "y": y, "height": height})
    result = []
    for line in sorted(lines, key=lambda ln: ln["y"]):
        pieces = sorted(line["items"], key=lambda it: along(it)[0])
        all_points = np.concatenate([p.box for p in pieces])
        x0, y0 = all_points.min(axis=0)
        x1, y1 = all_points.max(axis=0)
        result.append(TextLine(
            text=" ".join(p.text for p in pieces),
            confidence=round(float(np.mean([p.confidence for p in pieces])), 3),
            box=[[float(x0), float(y0)], [float(x1), float(y0)], [float(x1), float(y1)], [float(x0), float(y1)]],
        ))
    return result


@dataclass
class _Piece:
    text: str
    confidence: float
    box: np.ndarray


def read_text(image):
    """Full OCR: image -> list of TextLine in reading order."""
    boxes = detect_text_boxes(image)
    crops, flipped = _fix_upside_down([_crop_line(image, box) for box in boxes])
    if boxes and flipped > len(boxes) / 2:
        # Most lines were upside down = the whole photo is upside down.
        # Turn the box positions round too, so the reading order is correct.
        height, width = image.shape[:2]
        boxes = [_order_corners(np.array([[width - 1 - x, height - 1 - y] for x, y in box], dtype=np.float32))
                 for box in boxes]
    pieces = []
    for box, (text, confidence) in zip(boxes, recognise(crops)):
        if text.strip() and confidence >= config.OCR_MIN_TEXT_CONFIDENCE:
            pieces.append(_Piece(text, confidence, box))
    return _group_into_lines(pieces)


def find_text_preview(image, max_lines=None):
    """
    Quick check for 'describe' mode: is there REAL text, and what does the
    biggest piece say? Only the largest few boxes are read, to stay fast.
    Returns (number_of_text_lines_found, preview_text_or_empty).
    """
    max_lines = config.TEXT_CHECK_MAX_LINES if max_lines is None else max_lines
    boxes = detect_text_boxes(image)
    boxes = sorted(boxes, key=lambda b: -np.linalg.norm(b[0] - b[1]) * np.linalg.norm(b[0] - b[3]))[:max_lines]
    crops, _ = _fix_upside_down([_crop_line(image, box) for box in boxes])
    real = [(text, conf) for text, conf in recognise(crops)
            if conf >= 0.75 and sum(ch.isalnum() for ch in text) >= 3]
    preview = real[0][0] if real else ""
    if len(preview) > 40:
        preview = preview[:40].rsplit(" ", 1)[0] + " ..."
    return len(real), preview


def warm_up():
    """Load the three OCR models once (first photo is then faster)."""
    blank = np.full((64, 256, 3), 200, np.uint8)
    detect_text_boxes(blank)
    crops, _ = _fix_upside_down([blank])
    recognise(crops)
