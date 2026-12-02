# AI model files used by VisionMate

All models run offline with OpenCV (no internet, no API keys).

| File | What it does | Source | Licence |
|---|---|---|---|
| `yolox_s_int8.onnx` | Finds 80 kinds of everyday objects (YOLOX-S, 8-bit) | OpenCV Model Zoo (`object_detection_yolox_2022nov_int8bq.onnx`), original model by Megvii | Apache-2.0 |
| `ppocr_v4_det.onnx` | Finds where text is (PP-OCRv4 detector) | PaddleOCR, ONNX version from RapidOCR | Apache-2.0 |
| `ppocr_v4_rec.onnx` | Reads the characters (PP-OCRv4 recogniser) | PaddleOCR, ONNX version from RapidOCR | Apache-2.0 |
| `ppocr_cls.onnx` | Detects upside-down text lines | PaddleOCR, ONNX version from RapidOCR | Apache-2.0 |
| `ppocr_keys.txt` | The 6,623 characters the recogniser knows | PaddleOCR (`ppocr_keys_v1.txt`) | Apache-2.0 |

The full Apache License 2.0 text is in `LICENSE-Apache-2.0.txt`.
`visionmate/models.py` checks every file's SHA-256 checksum at start-up, so a missing or
damaged file is reported clearly.

Sample photos (`samples/`, `tests/data/`): `street_dog_bicycle.png` is the well-known test image
from the Darknet/YOLO project (public-domain style licence); `grace_hopper.png` is a U.S. Navy
photograph (public domain). All other sample images were generated for this project.
