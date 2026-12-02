# 👁️ VisionMate — AI Visual Assistant for Visually Impaired People

VisionMate helps people with low vision or blindness understand what is in front of them.
Point a phone camera, tap one big button, and VisionMate **speaks** the answer:

| Button | What it does | Example answer |
|---|---|---|
| **Describe scene** | Finds everyday objects (80 types) and says roughly where they are | "I can see a bicycle ahead, close by; and a dog on your left, close by." |
| **Read text** | Reads printed text: labels, signs, letters, medicine strips | "I found 3 lines of text. Bus No. 21. Railway Station via Gandhi Nagar." |
| **Identify colour** | Names the main colours in the middle of the photo | "The middle of the picture is mostly maroon, with some white." |

It also warns when a photo is **too dark** or **blurry** (a blind user cannot check this), works
with screen readers (TalkBack / VoiceOver), and runs **completely offline** on your own Wi-Fi.

> ⚠️ VisionMate gives rough, automatic descriptions and can be wrong. It must **not** be relied on
> for crossing roads, stairs, medicines or money.

---

## Works on laptop **and** phone

```
   ┌──────────────── same Wi-Fi or phone hotspot ────────────────┐
   │                                                              │
 Laptop  ──  runs VisionMate (Python + AI models)  ◄── photo ──  Phone
 (Windows / Ubuntu)                                 ── answer ──► (Android / iPhone browser,
   │                                                              speaks with the phone's voice)
   └── can also be used on its own with the webcam
```

* **Laptop:** double-click `run_windows.bat` → the browser opens → use the webcam or saved photos.
* **Phone:** scan the QR code shown on the laptop → tap a button → the phone camera opens → hear the answer.
  No app to install (you can "Add to Home screen").
* **Phone without a laptop:** put it on Hugging Face Spaces for free (see `docs/DEPLOYMENT.md`, Part F).

---

## Quick start (Windows)

1. Install **Python 3.12 or 3.13 (64-bit)** from python.org — tick **"Add python.exe to PATH"**.
2. Extract `VisionMate.zip` to `C:\Projects` (so `C:\Projects\VisionMate\app.py` exists).
3. Double-click **`run_windows.bat`**. The first run downloads about 70 MB of packages.
4. The browser opens at **http://localhost:8000**. On Windows' firewall question tick
   **Private networks → Allow** (needed for phones).
5. On your phone (same Wi-Fi): open the **"Open on your phone"** panel on the laptop and scan the QR code.

Ubuntu: `bash run_linux.sh`. PyCharm: press ▶ on `start.py`.
**Full step-by-step guide:** [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md).

---

## Folder structure

```
VisionMate/
├── start.py                  Launcher: checks Python, packages, AI models, port; shows phone QR code
├── app.py                    Flask web server (API + serves the web page)
├── requirements.txt          Packages: flask, waitress, opencv-python-headless 5, numpy, pillow, qrcode
├── run_windows.bat           Windows: double-click (laptop + phones)
├── run_windows_local.bat     Windows: this laptop only
├── run_linux.sh              Ubuntu / Linux
├── Dockerfile                For cloud hosting (Hugging Face Spaces)
├── pytest.ini
│
├── visionmate/               The Python "brain"
│   ├── config.py             All settings and limits
│   ├── models.py             Loads AI models once, checks checksums, thread-safe use
│   ├── imaging.py            Safe photo loading (EXIF rotation, size limits, odd formats)
│   ├── detector.py           Object detection - YOLOX-S
│   ├── ocr.py                Text reading - PP-OCRv4 (detect → rotate → recognise → reading order)
│   ├── colors.py             Colour naming (k-means + HSV rules)
│   ├── scene.py              Photo quality checks + spoken sentences (directions, distances)
│   ├── assistant.py          analyze(photo, mode) - joins everything together
│   ├── labels.py             80 object names, friendly names, plurals
│   └── network.py            Wi-Fi address + QR code for the phone
│
├── static/                   The web app (no internet needed, no frameworks)
│   ├── index.html            Big buttons, result area, settings
│   ├── style.css             High-contrast, large text, phone-first
│   ├── app.js                Camera, photo shrinking, upload, speech, screen-reader support
│   └── manifest.webmanifest, icon.svg, icon-192.png, icon-512.png
│
├── models/                   The AI models (25 MB, Apache-2.0) + licences
├── samples/                  Demo photos (medicine label, bus sign, shirt, street, dark photo)
├── tests/                    157 automated tests (python -m pytest)
└── docs/
    ├── DEPLOYMENT.md         Laptop, PyCharm, Ubuntu, phone over Wi-Fi/hotspot, cloud, troubleshooting
    ├── TEST_CASES.md         Sample photos with their expected results (generated from real runs)
    ├── PROJECT_REPORT.md     Project report
    └── PRESENTATION_SCRIPT.md  Demo script + likely viva questions
```

---

## How it works

1. **Capture** — the phone's own camera app opens (works over plain Wi-Fi, no HTTPS needed).
2. **Shrink** — the browser resizes the photo to ≤1600 px (4 MB → ~300 KB, fast upload).
3. **Analyse** on the laptop with OpenCV's deep-learning module:
   * **YOLOX-S** object detector (COCO, 80 classes) → boxes → *left / ahead / right* and *very close / close by / further away*
   * **PP-OCRv4** text detector + direction classifier + recogniser → lines in reading order
   * **k-means colour clustering** → colour names
   * **Brightness and blur checks** → "too dark" / "may be blurry" warnings
4. **Speak** — the phone reads the answer aloud with its built-in voice (Web Speech API, offline),
   and the text is announced to screen readers.

Photos are processed in memory and **never saved**.

## Tests

```bat
python -m pytest
```
Expected: **140 passed, 1 skipped** (or **157 passed** with the optional `playwright` package, which
adds 17 tests that drive the web page in a real browser at phone and laptop size). They cover imaging,
models, detection, OCR accuracy on photo-like pages, colours, sentences, the web API (including four
phones at once) and the launcher really starting the server. An automated accessibility audit (axe-core, WCAG 2.1 AA) found
**0 violations** on phone and laptop layouts.

Tested on Python **3.10, 3.13 and 3.14** with OpenCV 5.0.

## Main limitations

Reads English only (printed, not handwriting); sometimes joins words in CAPITAL LETTERS; knows only
80 object types; directions and distances are rough guesses from a single photo; colours change
with lighting. See `docs/PROJECT_REPORT.md` for the full list and future scope.
