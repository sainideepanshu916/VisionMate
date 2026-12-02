"""
assistant.py - The main entry point: photo bytes + mode  ->  result dictionary.

Modes:
  describe - objects, rough directions, text present?, light and blur warnings
  read     - read all printed text aloud
  colour   - the main colours in the middle of the photo + light level

The photo is processed in memory only. Nothing is saved to disk.
"""

import time

import numpy as np

from visionmate import colors, config, detector, ocr, scene
from visionmate.imaging import load_image, shrink

MODES = ("describe", "read", "color")
MODE_ALIASES = {"colour": "color", "text": "read", "scene": "describe"}

SAFETY_NOTE = ("VisionMate gives rough, automatic descriptions and can be wrong. Do not rely "
               "on it for crossing roads, steps, medicines or money.")


def normalise_mode(mode):
    mode = (mode or "describe").strip().lower()
    mode = MODE_ALIASES.get(mode, mode)
    if mode not in MODES:
        raise ValueError(f"Unknown mode '{mode}'. Use one of: {', '.join(MODES)}.")
    return mode


def analyze(data, mode="describe"):
    """Analyse one photo. Raises ImageError / ValueError with user-friendly messages."""
    mode = normalise_mode(mode)
    started = time.perf_counter()
    image = load_image(data)
    original_height, original_width = image.shape[:2]
    quality = scene.photo_quality(image, mode)
    result = {
        "mode": mode,
        "image": {"width": original_width, "height": original_height},
        "quality": quality,
        "warnings": list(quality["warnings"]),
        "objects": [],
        "text": {"lines": [], "full": ""},
        "colors": [],
        "safety_note": SAFETY_NOTE,
    }

    if mode == "describe":
        small, _ = shrink(image, config.MAX_SIDE_GENERAL)
        detections = detector.detect_objects(small)
        sentence, groups = scene.describe_objects(detections)
        text_lines, preview = ocr.find_text_preview(small)
        result["objects"] = [{"name": d.name, "confidence": d.confidence, "box": scene.clamp_box(d.box),
                              "direction": scene.direction(d.box), "distance": scene.distance(d.box)}
                             for d in detections]
        result["groups"] = groups
        result["text_regions"] = text_lines
        result["text_preview"] = preview
        speech = [sentence, scene.summarise_text_presence(text_lines, preview)]

    elif mode == "read":
        small, _ = shrink(image, config.MAX_SIDE_OCR)
        lines = ocr.read_text(small)
        height, width = small.shape[:2]
        result["text"] = {
            "full": "\n".join(line.text for line in lines),
            "lines": [{"text": line.text, "confidence": line.confidence,
                       "box": scene.clamp_box((line.box[0][0] / width, line.box[0][1] / height,
                                               (line.box[2][0] - line.box[0][0]) / width,
                                               (line.box[2][1] - line.box[0][1]) / height))}
                      for line in lines],
        }
        speech = [scene.speech_for_text(lines)]

    else:  # colour
        small, _ = shrink(image, config.MAX_SIDE_GENERAL)
        found = colors.main_colours(small)
        result["colors"] = [{"name": c.name, "share": c.share, "rgb": list(c.rgb)} for c in found]
        speech = [colors.describe_colours(found)]
        if not quality["warnings"]:                 # light level is useful too ("is the light on?")
            speech.append(scene.brightness_sentence(quality))

    # "message" = the answer itself (shown on screen next to the warnings list).
    # "speech"  = warnings first (dark / blurry), so the user knows to retake the photo, then the answer.
    result["message"] = " ".join(part for part in speech if part)
    spoken = [part for part in result["warnings"] + speech if part]
    result["speech"] = " ".join(dict.fromkeys(spoken))          # drop repeated sentences
    result["timing_ms"] = round((time.perf_counter() - started) * 1000)
    return result


def warm_up():
    """Load every model once, so problems show at start-up and the first photo is fast."""
    detector.detect_objects(np.full((320, 320, 3), 128, np.uint8))
    ocr.warm_up()
