"""Colour names, photo-quality warnings and the spoken scene description."""

import cv2
import numpy as np
import pytest

from helpers import DATA, solid
from visionmate import colors, scene
from visionmate.detector import Detection
from visionmate.ocr import TextLine


@pytest.mark.parametrize("rgb,name", [
    ((255, 0, 0), "red"), ((0, 128, 0), "green"), ((0, 0, 255), "blue"), ((255, 255, 0), "yellow"),
    ((255, 165, 0), "orange"), ((128, 0, 128), "purple"), ((255, 192, 203), "pink"),
    ((139, 69, 19), "brown"), ((0, 0, 128), "navy blue"), ((128, 0, 0), "maroon"),
    ((128, 128, 0), "olive"), ((64, 224, 208), "turquoise"), ((255, 255, 255), "white"),
    ((0, 0, 0), "black"), ((128, 128, 128), "grey"), ((192, 192, 192), "light grey"),
    ((135, 206, 235), "sky blue"), ((0, 100, 0), "dark green"),
])
def test_colour_names(rgb, name):
    assert colors.name_colour(rgb) == name


def test_main_colours_of_a_shirt_with_a_white_badge():
    image = solid((128, 0, 0), (400, 300))
    image[110:190, 150:250] = 255
    found = colors.main_colours(image)
    assert {c.name for c in found[:2]} == {"white", "maroon"}
    assert sum(c.share for c in found) == pytest.approx(1.0, abs=0.01)
    assert "mostly" in colors.describe_colours(found)


def test_single_colour_sentence():
    assert colors.describe_colours(colors.main_colours(solid((0, 0, 255)))) == "The middle of the picture is blue."


def test_colour_result_is_repeatable():
    image = cv2.imread(str(DATA / "street_dog_bicycle.png"))
    assert colors.main_colours(image) == colors.main_colours(image)


# ---------------------------------------------------------------- quality
def test_good_photo_has_no_warnings():
    quality = scene.photo_quality(cv2.imread(str(DATA / "street_dog_bicycle.png")))
    assert quality["light"] == "good" and quality["warnings"] == []


def test_dark_photo_warning():
    dark = (cv2.imread(str(DATA / "street_dog_bicycle.png")) * 0.1).astype(np.uint8)
    quality = scene.photo_quality(dark)
    assert quality["light"] == "very dark" and "torch" in quality["warnings"][0]


def test_blurry_photo_warning():
    blurry = cv2.GaussianBlur(cv2.imread(str(DATA / "street_dog_bicycle.png")), (0, 0), 4)
    assert any("blurry" in w for w in scene.photo_quality(blurry)["warnings"])


def test_bright_warning_not_given_for_white_pages():
    white = np.full((300, 300, 3), 250, np.uint8)
    assert scene.photo_quality(white)["light"] == "very bright"
    assert not any("bright" in w for w in scene.photo_quality(white, mode="read")["warnings"])


def test_plain_surface_is_not_called_blurry():
    wall = solid((200, 190, 170))
    assert scene.photo_quality(wall)["warnings"] == []
    assert scene.photo_quality(wall, mode="color")["warnings"] == []


def test_dark_clothes_are_not_called_dim_light():
    navy = solid((30, 50, 110))
    assert scene.photo_quality(navy)["light"] == "dim"
    assert scene.photo_quality(navy, mode="color")["warnings"] == []


def test_very_dark_colour_photo_gets_a_careful_warning():
    warnings = scene.photo_quality(solid((10, 10, 15)), mode="color")["warnings"]
    assert len(warnings) == 1 and "If the object is not black" in warnings[0]


# ------------------------------------------------------------- directions
@pytest.mark.parametrize("box,where", [((0.0, 0.2, 0.2, 0.2), "on your left"), ((0.4, 0.2, 0.2, 0.2), "ahead"),
                                       ((0.8, 0.2, 0.2, 0.2), "on your right")])
def test_direction(box, where):
    assert scene.direction(box) == where


@pytest.mark.parametrize("box,how_far", [((0.1, 0.1, 0.8, 0.8), "very close"), ((0.4, 0.3, 0.3, 0.3), "close by"),
                                         ((0.4, 0.4, 0.05, 0.1), "further away")])
def test_distance(box, how_far):
    assert scene.distance(box) == how_far


def det(name, box, coco=None):
    return Detection(name=name, coco_name=coco or name, confidence=0.9, box=box)


def test_sentence_groups_and_orders_objects():
    detections = [det("chair", (0.05, 0.5, 0.2, 0.3)), det("person", (0.4, 0.05, 0.2, 0.9)),
                  det("person", (0.45, 0.2, 0.1, 0.3)), det("bottle", (0.8, 0.6, 0.05, 0.1))]
    sentence, groups = scene.describe_objects(detections)
    assert sentence.startswith("I can see 2 people ahead, very close; a chair on your left")
    assert sentence.endswith("and a bottle on your right, further away.")
    assert [g["count"] for g in groups] == [2, 1, 1]


def test_too_many_objects_are_summarised():
    detections = [det("cup", (i / 10, 0.5, 0.05, 0.05)) for i in range(10)] + \
                 [det(name, (0.5, 0.5, 0.05, 0.05)) for name in ("book", "clock", "vase", "bowl", "spoon", "fork", "apple")]
    sentence, _ = scene.describe_objects(detections)
    assert "more thing" in sentence


def test_no_objects_sentence():
    sentence, groups = scene.describe_objects([])
    assert "could not recognise" in sentence and groups == []


def line(text):
    return TextLine(text=text, confidence=0.9, box=[[0, 0], [1, 0], [1, 1], [0, 1]])


def test_text_speech_pauses_between_lines_but_not_inside_sentences():
    speech = scene.speech_for_text([line("Take one tablet"), line("after food"), line("Shake well")])
    assert speech == "I found 3 lines of text. Take one tablet after food. Shake well."


def test_very_long_text_is_cut_short():
    speech = scene.speech_for_text([line("word " * 60)] * 10)
    assert "too long to read aloud completely" in speech and len(speech) < 1800


def test_no_text_speech_gives_advice():
    assert "centimetres" in scene.speech_for_text([])


def test_clamp_box():
    assert scene.clamp_box((-0.1, 0.5, 0.5, 0.8)) == [0.0, 0.5, 0.5, 0.5]
