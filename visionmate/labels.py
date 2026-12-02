"""
labels.py - The 80 object types the detector knows (COCO dataset), with
friendlier spoken names, plurals and which objects to mention first.
"""

COCO_CLASSES = [
    "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat",
    "traffic light", "fire hydrant", "stop sign", "parking meter", "bench", "bird", "cat", "dog",
    "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella",
    "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite",
    "baseball bat", "baseball glove", "skateboard", "surfboard", "tennis racket", "bottle",
    "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich",
    "orange", "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch",
    "potted plant", "bed", "dining table", "toilet", "tv", "laptop", "mouse", "remote",
    "keyboard", "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book",
    "clock", "vase", "scissors", "teddy bear", "hair drier", "toothbrush",
]

# Names that sound more natural when spoken (Indian English)
FRIENDLY_NAMES = {
    "motorcycle": "motorbike",
    "airplane": "aeroplane",
    "couch": "sofa",
    "potted plant": "plant",
    "dining table": "table",
    "tv": "TV screen",
    "cell phone": "mobile phone",
    "remote": "remote control",
    "mouse": "computer mouse",
    "refrigerator": "fridge",
    "hair drier": "hair dryer",
    "sports ball": "ball",
    "donut": "doughnut",
}

IRREGULAR_PLURALS = {
    "person": "people",
    "knife": "knives",
    "computer mouse": "computer mice",
    "sheep": "sheep",
    "skis": "skis",
    "scissors": "scissors",
    "bus": "buses",
    "wine glass": "wine glasses",
    "sandwich": "sandwiches",
    "toothbrush": "toothbrushes",
    "bench": "benches",
    "hot dog": "hot dogs",
}

# Mentioned first because they matter most for moving around safely
PRIORITY = {
    "person": 0, "car": 1, "bus": 1, "truck": 1, "motorcycle": 1, "bicycle": 1, "train": 1,
    "dog": 2, "cow": 2, "horse": 2, "traffic light": 2, "stop sign": 2,
    "chair": 3, "bench": 3, "dining table": 3, "couch": 3, "bed": 3, "potted plant": 3,
    "fire hydrant": 3, "suitcase": 3, "toilet": 3, "sink": 3, "refrigerator": 3,
}
DEFAULT_PRIORITY = 5


def friendly_name(coco_name):
    return FRIENDLY_NAMES.get(coco_name, coco_name)


def plural(name):
    if name in IRREGULAR_PLURALS:
        return IRREGULAR_PLURALS[name]
    if name.endswith(("s", "x", "ch", "sh")):
        return name + "es"
    return name + "s"


def with_article(name):
    """'a chair', 'an apple', 'a TV screen'."""
    if name in ("scissors", "skis"):
        return "a pair of " + name
    return ("an " if name[0].lower() in "aeiou" else "a ") + name
