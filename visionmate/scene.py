"""
scene.py - Turns raw results into helpful spoken sentences.

  * photo_quality()     - is the photo too dark, too bright or blurry?
                          (a blind user cannot check this themselves)
  * describe_objects()  - "2 people ahead, close by; a chair on your left ..."

Directions and distances are ROUGH guesses from where an object appears in
the photo and how big it looks. They are not measurements.
"""

from collections import OrderedDict

import cv2
import numpy as np

from visionmate import config
from visionmate.labels import DEFAULT_PRIORITY, PRIORITY, plural, with_article


# ---------------------------------------------------------------------------
# Photo quality
# ---------------------------------------------------------------------------
def photo_quality(image, mode="describe"):
    """
    Return a dict with brightness, sharpness, a light-level word and warnings.
    mode="read":  a white page is meant to be bright, so no "too bright" warning.
    mode="color": a dark object (navy shirt) is not the same as dim light, so no "dim" warning.
    """
    grey = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = grey.shape
    if max(height, width) > 640:                      # measure on a standard size
        scale = 640 / max(height, width)
        grey = cv2.resize(grey, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    brightness = float(grey.mean())
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    contrast = float(grey.std())

    warnings = []
    if brightness < config.DARK_BRIGHTNESS:
        light = "very dark"
        if mode == "color":       # a black shirt also looks "very dark" - so do not be too sure
            warnings.append("The picture is very dark. If the object is not black or dark, "
                            "turn on a light and try again.")
        else:
            warnings.append("The photo is very dark. Turn on a light or the phone torch, then try again.")
    elif brightness < config.DIM_BRIGHTNESS:
        light = "dim"
        if mode != "color":
            warnings.append("The light is dim, so results may be less accurate.")
    elif brightness > config.BRIGHT_BRIGHTNESS:
        light = "very bright"
        if mode != "read":
            warnings.append("The photo is very bright. Avoid pointing the camera at a lamp or window.")
    else:
        light = "good"
    # Low sharpness on a plain surface (wall, shirt) is normal - only call it blurry when the
    # photo has enough contrast to contain detail. Colour mode does not need a sharp photo.
    if (mode != "color" and sharpness < config.BLUR_THRESHOLD and contrast >= config.MIN_CONTRAST_FOR_BLUR
            and brightness >= config.DARK_BRIGHTNESS):
        warnings.append("The photo may be blurry. Hold the phone steady and try again.")
    return {"brightness": round(brightness, 1), "sharpness": round(sharpness, 1),
            "contrast": round(contrast, 1), "light": light, "warnings": warnings}


# ---------------------------------------------------------------------------
# Where is it?  (rough direction and distance)
# ---------------------------------------------------------------------------
def direction(box):
    """Box (x, y, w, h) as fractions -> 'on your left' / 'ahead' / 'on your right'."""
    centre_x = box[0] + box[2] / 2
    if centre_x < 0.35:
        return "on your left"
    if centre_x > 0.65:
        return "on your right"
    return "ahead"


def distance(box):
    """Bigger in the photo usually means closer to the camera."""
    area = box[2] * box[3]
    if area >= 0.30 or box[3] >= 0.85:
        return "very close"
    if area >= 0.06 or box[3] >= 0.45:
        return "close by"
    return "further away"


_DISTANCE_ORDER = {"very close": 0, "close by": 1, "further away": 2}


def describe_objects(detections):
    """
    Group objects by name and direction and build one spoken sentence.
    Returns (sentence, groups) where groups is a list of dicts for the screen.
    """
    if not detections:
        return ("I could not recognise any common objects. Try moving the phone slowly or "
                "stepping back a little.", [])

    groups = OrderedDict()
    for det in detections:
        key = (det.name, direction(det.box))
        group = groups.setdefault(key, {"name": det.name, "coco_name": det.coco_name,
                                        "direction": key[1], "count": 0, "distance": "further away",
                                        "largest": 0.0})
        group["count"] += 1
        area = det.box[2] * det.box[3]
        if area > group["largest"]:
            group["largest"] = area
            group["distance"] = distance(det.box)

    ordered = sorted(groups.values(), key=lambda g: (PRIORITY.get(g["coco_name"], DEFAULT_PRIORITY),
                                                     _DISTANCE_ORDER[g["distance"]], -g["largest"]))
    spoken = ordered[:config.MAX_OBJECTS_SPOKEN]
    parts = []
    for group in spoken:
        what = with_article(group["name"]) if group["count"] == 1 else f"{group['count']} {plural(group['name'])}"
        parts.append(f"{what} {group['direction']}, {group['distance']}")
    if len(parts) == 1:
        sentence = f"I can see {parts[0]}."
    else:
        sentence = "I can see " + "; ".join(parts[:-1]) + "; and " + parts[-1] + "."
    remaining = sum(g["count"] for g in ordered[len(spoken):])
    if remaining:
        sentence += f" There {'is' if remaining == 1 else 'are'} {remaining} more thing{'s' if remaining != 1 else ''} as well."
    for group in ordered:
        group.pop("largest", None)
    return sentence, ordered


def summarise_text_presence(text_line_count, preview=""):
    if text_line_count == 0:
        return ""
    sample = f' Part of it says: "{preview}".' if preview else ""
    return f"There is some text in the picture.{sample} Choose Read text to hear all of it."


def speech_for_text(lines):
    """Lines of text -> sentence to speak (shortened if very long)."""
    if not lines:
        return ("I could not find any readable text. Hold the phone about 20 to 30 centimetres "
                "from the text, keep it steady, and make sure there is good light.")
    count = len(lines)
    intro = f"I found {count} line{'s' if count != 1 else ''} of text. "
    texts = [line.text.strip() for line in lines if line.text.strip()]
    spoken, total = [], 0
    for index, text in enumerate(texts):
        following = texts[index + 1] if index + 1 < len(texts) else ""
        # A line that ends without punctuation and is followed by a line starting with a
        # small letter is the same sentence (e.g. a paragraph) - keep reading without a pause.
        continues = bool(following) and following[0].islower()
        if text[-1] not in ".!?:;,-" and not continues:
            text += "."                                   # makes the voice pause between lines
        if total + len(text) > config.OCR_MAX_CHARACTERS_SPOKEN:
            spoken.append("The text continues, but it is too long to read aloud completely.")
            break
        spoken.append(text)
        total += len(text)
    return intro + " ".join(spoken)


def brightness_sentence(quality):
    return {
        "very dark": "It is very dark.",
        "dim": "The picture is quite dark - either the light is dim or the object is dark.",
        "very bright": "There is very bright light, perhaps a lamp or window.",
        "good": "The light level is good.",
    }[quality["light"]]


def clamp_box(box):
    """Keep a fraction box inside 0..1 (for drawing on screen)."""
    x, y, w, h = (float(np.clip(v, 0.0, 1.0)) for v in box)
    return [round(x, 4), round(y, 4), round(min(w, 1 - x), 4), round(min(h, 1 - y), 4)]
