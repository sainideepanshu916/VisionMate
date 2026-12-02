"""Model files, thread safety and object detection."""

import threading

import cv2
import numpy as np
import pytest

from helpers import DATA
from visionmate import detector, models
from visionmate.labels import COCO_CLASSES, FRIENDLY_NAMES, plural, with_article


def test_all_model_files_present_and_correct():
    assert models.check_model_files() == []


def test_opencv_is_new_enough():
    assert int(cv2.__version__.split(".")[0]) >= models.MIN_OPENCV_MAJOR


def test_damaged_model_file_is_reported(tmp_path, monkeypatch):
    for name in models.MODEL_FILES:
        (tmp_path / name).write_bytes(b"not a real model")
    monkeypatch.setattr(models, "MODELS_DIR", tmp_path)
    problems = models.check_model_files()
    assert len(problems) == len(models.MODEL_FILES)
    assert all("damaged" in p for p in problems)


def test_missing_model_file_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(models, "MODELS_DIR", tmp_path)
    assert all("Missing" in p for p in models.check_model_files())
    with pytest.raises(models.ModelError):
        models.LockedNet("yolox_s_int8.onnx")


def test_character_list():
    characters = models.load_character_list()
    assert len(characters) == 6623
    assert all(c in characters for c in "AZaz09.,:%")


def test_dog_and_bicycle_found():
    image = cv2.imread(str(DATA / "street_dog_bicycle.png"))
    found = {d.coco_name: d for d in detector.detect_objects(image)}
    assert {"dog", "bicycle"} <= set(found)
    dog = found["dog"]
    assert dog.confidence > 0.8
    assert dog.box[0] + dog.box[2] / 2 < 0.5            # the dog is in the left half
    for d in found.values():
        x, y, w, h = d.box
        assert 0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1


def test_person_found():
    image = cv2.imread(str(DATA / "grace_hopper.png"))
    assert "person" in [d.coco_name for d in detector.detect_objects(image)]


@pytest.mark.parametrize("colour", [0, 128, 255])
def test_plain_image_has_no_objects(colour):
    assert detector.detect_objects(np.full((480, 640, 3), colour, np.uint8)) == []


def test_tall_and_wide_images():
    image = cv2.imread(str(DATA / "street_dog_bicycle.png"))
    tall = cv2.copyMakeBorder(image, 400, 400, 0, 0, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    wide = cv2.copyMakeBorder(image, 0, 0, 500, 500, cv2.BORDER_CONSTANT, value=(255, 255, 255))
    for picture in (tall, wide):
        assert "dog" in [d.coco_name for d in detector.detect_objects(picture)]


def test_detection_is_thread_safe():
    """Several phones at once: results must be identical and nothing may crash."""
    image = cv2.imread(str(DATA / "street_dog_bicycle.png"))
    expected = detector.detect_objects(image)
    results, errors = [], []

    def worker():
        try:
            results.append(detector.detect_objects(image))
        except Exception as error:          # pragma: no cover - only on failure
            errors.append(error)

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    assert all(r == expected for r in results)


def test_labels():
    assert len(COCO_CLASSES) == 80
    assert set(FRIENDLY_NAMES) <= set(COCO_CLASSES)
    assert plural("person") == "people" and plural("bus") == "buses" and plural("chair") == "chairs"
    assert with_article("apple") == "an apple" and with_article("dog") == "a dog"
    assert with_article("scissors") == "a pair of scissors"
