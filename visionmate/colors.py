"""
colors.py - Names the main colours in the middle of a photo
(useful for choosing clothes, sorting things, checking fruit, etc.).

How it works:
  1. Take the centre of the photo (where the user points the camera).
  2. Group similar pixels with k-means clustering (in the LAB colour space,
     which matches human colour perception better than RGB).
  3. Give each group a name using simple rules on hue, saturation and brightness.

Limitation: colours change with lighting (yellow bulbs make white look cream),
so results are best in daylight or white light.
"""

from dataclasses import dataclass

import cv2
import numpy as np

CENTRE_FRACTION = 0.4          # use the middle 40 % of the width and height
CLUSTERS = 3
MIN_SHARE_TO_MENTION = 0.2


@dataclass
class ColourResult:
    name: str
    share: float              # 0..1 of the centre area
    rgb: tuple


def name_colour(rgb):
    """(r, g, b) 0-255 -> a simple English colour name."""
    pixel = np.uint8([[list(rgb)[::-1]]])                       # one BGR pixel
    hue, sat, val = cv2.cvtColor(pixel, cv2.COLOR_BGR2HSV_FULL)[0, 0]
    hue = hue / 255.0 * 360.0
    sat, val = sat / 255.0, val / 255.0

    if val < 0.16:
        return "black"
    if sat < 0.12 or (sat < 0.2 and val < 0.3):
        if val > 0.88:
            return "white"
        if val > 0.62:
            return "light grey"
        if val > 0.35:
            return "grey"
        return "dark grey"
    if 25 <= hue < 65 and sat < 0.35 and val > 0.75:
        return "cream"
    if 10 <= hue < 45 and val < 0.65:
        return "brown"

    if hue < 12 or hue >= 345:
        base = "red"
        if val > 0.75 and sat < 0.45:
            return "pink"
        if val < 0.68:
            return "maroon"
    elif hue < 40:
        base = "orange"
    elif hue < 68:
        base = "yellow"
        if val < 0.6:
            return "olive"
    elif hue < 165:
        base = "green"
    elif hue < 195:
        base = "turquoise"
    elif hue < 255:
        base = "blue"
        if val < 0.55 and sat > 0.5:
            return "navy blue"
        if sat < 0.55 and val > 0.75:
            return "sky blue"
    elif hue < 315:
        base = "purple"
    else:
        base = "pink" if val > 0.6 else "purple"

    if val < 0.45:
        return "dark " + base
    if sat < 0.45 and val > 0.8:
        return "light " + base
    return base


def main_colours(image):
    """Return the main colours in the centre of the photo, biggest first."""
    height, width = image.shape[:2]
    dy, dx = int(height * (1 - CENTRE_FRACTION) / 2), int(width * (1 - CENTRE_FRACTION) / 2)
    centre = image[dy:height - dy, dx:width - dx]
    centre = cv2.resize(centre, (64, 64), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(centre, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float32)

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(12345)                                  # same photo -> same answer
    _, labels, centres = cv2.kmeans(lab, CLUSTERS, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.flatten(), minlength=CLUSTERS)

    named = {}
    for index in np.argsort(-counts):
        lab_pixel = np.uint8([[centres[index]]])
        b, g, r = cv2.cvtColor(lab_pixel, cv2.COLOR_LAB2BGR)[0, 0]
        name = name_colour((int(r), int(g), int(b)))
        share = counts[index] / counts.sum()
        if name in named:                                  # two clusters, same name -> merge
            named[name].share += share
        else:
            named[name] = ColourResult(name, share, (int(r), int(g), int(b)))
    results = sorted(named.values(), key=lambda c: c.share, reverse=True)
    for result in results:
        result.share = round(float(result.share), 3)
    return results


def describe_colours(results):
    """Sentence for speaking, e.g. 'mostly dark blue, with some white'."""
    if not results:
        return "I could not work out the colour."
    first = results[0]
    others = [c.name for c in results[1:] if c.share >= MIN_SHARE_TO_MENTION]
    if first.share >= 0.85 or not others:
        sentence = f"The middle of the picture is {first.name}."
    else:
        sentence = f"The middle of the picture is mostly {first.name}, with some {' and '.join(others)}."
    return sentence
