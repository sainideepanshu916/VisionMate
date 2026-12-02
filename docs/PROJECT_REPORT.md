# Project Report

## VisionMate — AI Visual Assistant for Visually Impaired People

| | |
|---|---|
| **Student name** | _________________________ |
| **Roll number** | _________________________ |
| **Course / Semester** | BCA — ______ semester |
| **College** | _________________________ |
| **Project guide** | _________________________ |
| **Session** | 2026–27 |
| **Technology** | Python, Flask, OpenCV (DNN), YOLOX, PaddleOCR PP-OCRv4, HTML/CSS/JavaScript, Web Speech API |

---

## Abstract

People with visual impairments often need help to identify objects around them, read printed text
(medicine labels, bus boards, letters) and recognise colours. VisionMate is a web-based assistant
that runs on an ordinary laptop and is used from any phone browser over Wi-Fi. The user taps one of
three large buttons, the phone's camera takes a photo, and VisionMate speaks the answer using the
phone's built-in voice. It combines three pre-trained deep-learning models — **YOLOX-S** for object
detection and **PP-OCRv4** for text detection, orientation and recognition — executed offline with
OpenCV's DNN module, plus classical image processing for colour naming and photo-quality checks
(darkness, blur). Detected objects are turned into short spoken sentences with rough directions
("on your left") and distances ("close by"). On photo-like test pages the text reader achieved a
character error rate below 1 %, a full analysis takes about 0.6–1.5 seconds on a 2-core computer,
an automated WCAG 2.1 AA audit found no accessibility violations, and 157 automated tests pass. The
system clearly warns that it is an aid and must not be relied on for safety-critical decisions.

---

## 1. Introduction

India has one of the largest populations of people with visual impairment in the world. Everyday
tasks that sighted people do in a second — checking the expiry date on a medicine strip, finding the
right bus, choosing a shirt colour, knowing whether someone is in the room — can require help from
another person.

Smartphones are now common and have good cameras, and computer vision models can recognise objects
and read text. VisionMate brings these together in a simple, low-cost, offline system that a student
can build and explain, and that works with the phones people already own.

## 2. Problem Statement

Visually impaired people need a simple tool that can, from a single photo:

1. say what common objects are in front of them and roughly where,
2. read printed text aloud,
3. name colours,
4. tell them when the photo is unusable (too dark or blurry) so they can retake it,

— **without** paid services, without a constant internet connection, without installing an app,
and in a way that works with screen readers.

## 3. Objectives

1. Detect everyday objects and describe their direction and approximate distance in speech.
2. Read printed English text in correct reading order, including tilted or upside-down photos.
3. Identify the dominant colours in the centre of the photo.
4. Detect dark and blurry photos and warn the user.
5. Provide a large-button, high-contrast, screen-reader-friendly interface that speaks results.
6. Run on a laptop (Windows/Ubuntu) and be usable from Android and iPhone browsers over Wi-Fi.
7. Work offline, with no paid APIs, and never store the user's photos.
8. Test the system thoroughly, including accuracy, error handling, accessibility and deployment.

## 4. Scope

**In scope:** single-photo analysis; 80 COCO object classes; printed English text; colour naming;
laptop server with phone/laptop browsers on the same network; optional free cloud hosting.

**Out of scope:** real-time navigation, obstacle avoidance, road crossing, currency recognition,
face recognition, handwriting, Indian-language scripts, medical advice.

## 5. Existing Systems

Apps such as **Microsoft Seeing AI**, **Google Lookout** and **Be My Eyes** offer scene description
and text reading on phones. They are excellent but are closed-source, may depend on cloud services
or specific phones, and cannot be studied or modified. VisionMate is an open, explainable student
implementation of the same core ideas using freely licensed models, designed to run on hardware a
college already has.

## 6. Tools and Technologies

| Tool | Purpose |
|---|---|
| Python 3.10–3.14 | Main language |
| Flask + Waitress | Web server (API and web page); Waitress is a production server that works on Windows |
| OpenCV 5 (`cv2.dnn`) | Runs the ONNX deep-learning models on the CPU; image processing |
| NumPy, Pillow | Array maths; safe image decoding (EXIF rotation, formats) |
| YOLOX-S (int8) | Object detection, 80 COCO classes |
| PP-OCRv4 (det + cls + rec) | Text detection, orientation, recognition |
| qrcode | QR code so a phone can open the app |
| HTML, CSS, JavaScript | Phone-first interface, camera capture, photo resizing |
| Web Speech API | Speaking the results with the device's own voice (offline) |
| pytest, Playwright, axe-core | Automated testing, browser testing, accessibility audit |

**Why OpenCV 5 and not onnxruntime?** On Windows, onnxruntime needs the Microsoft Visual C++
runtime DLLs, which a fresh PC may not have ("DLL load failed"). OpenCV's wheel has no such
dependency, and OpenCV 5 can run the PP-OCRv4 recogniser, which OpenCV 4 cannot. OpenCV's outputs
were cross-checked against onnxruntime: maximum difference about 3 × 10⁻⁵.

## 7. System Design

### 7.1 Architecture

```
 Phone / laptop browser                               Laptop (or cloud) - Python
┌───────────────────────────┐   HTTP over Wi-Fi   ┌──────────────────────────────────────────┐
│ index.html + app.js       │  POST /api/analyze  │ app.py (Flask, Waitress, 4 threads)      │
│ • 3 big buttons           │ ──── photo+mode ──► │   └─ assistant.analyze(photo, mode)      │
│ • camera (capture=)       │                     │        ├─ imaging.py  (EXIF, limits)     │
│ • shrink photo ≤1600 px   │ ◄─── JSON ───────── │        ├─ scene.py    (quality, words)   │
│ • speak (Web Speech API)  │   speech, objects,  │        ├─ detector.py (YOLOX-S)          │
│ • aria-live for screen    │   text, colours     │        ├─ ocr.py      (PP-OCRv4 ×3)      │
│   readers, vibration      │                     │        └─ colors.py   (k-means + HSV)    │
└───────────────────────────┘                     │ models.py: load once, SHA-256, locks     │
                                                  └──────────────────────────────────────────┘
```

### 7.2 Modules

| Module | Responsibility |
|---|---|
| `imaging.py` | Decode JPEG/PNG/WebP/BMP/GIF, apply EXIF rotation, convert RGBA/CMYK/16-bit to RGB, refuse decompression bombs, non-images and tiny images |
| `models.py` | Model registry with SHA-256 checksums, lazy loading, one lock per network (thread safety) |
| `detector.py` | Letterbox to 640×640, YOLOX decoding, class-aware NMS, boxes as fractions |
| `ocr.py` | DB text detection → box post-processing → perspective crop → 180° classifier → batched recognition → CTC decoding → reading order |
| `colors.py` | Centre crop, k-means (k = 3) in LAB space, rule-based colour names |
| `scene.py` | Brightness/blur/contrast checks; direction and distance words; grouping and sentence building |
| `assistant.py` | One entry point `analyze(photo, mode)`; returns message, speech, warnings, details, timing |
| `network.py` | Finds the laptop's Wi-Fi address; QR codes (SVG for the page, text for the terminal) |
| `app.py` | Routes, error handlers, security headers (Content-Security-Policy etc.) |
| `start.py` | Checks Python/packages/models/port, warms up models, prints phone URL + QR, starts Waitress |
| `static/app.js` | Camera, resizing, upload with timeout, speech (chunked), voices, settings, preview drawing |

### 7.3 API

| Method & path | Input | Output |
|---|---|---|
| `POST /api/analyze` | `image` (file), `mode` = describe / read / color | `{speech, message, warnings, objects, text, colors, quality, timing_ms}` |
| `GET /api/health` | – | `{status, version, problems}` |
| `GET /api/info` | – | `{lan_urls, safety_note}` |
| `GET /api/qr.svg` | – | QR code for the phone address |

## 8. Methodology

### 8.1 Object detection (YOLOX-S)
1. **Letterbox:** scale the photo so the longer side is 640 px and pad to 640×640 with grey (114),
   keeping the aspect ratio.
2. The network outputs 8,400 candidates (grid cells at strides 8, 16, 32), each with box offsets,
   an objectness score and 80 class scores.
3. Decode: centre = (offset + cell) × stride, size = e^(w,h) × stride; score = objectness × class score.
4. Keep scores ≥ 0.40 and remove duplicates with **class-aware Non-Maximum Suppression** (IoU 0.45).
5. Convert boxes back to the original photo and express them as fractions (0–1).

The 8-bit "block-quantised" model (9.7 MB) gave the same detections as the 36 MB float model on
the test images, so the smaller file was chosen.

### 8.2 Spoken description
* **Direction** from the box centre x: < 0.35 → "on your left", > 0.65 → "on your right", else "ahead".
* **Distance** from apparent size: area ≥ 30 % or height ≥ 85 % → "very close"; area ≥ 6 % or
  height ≥ 45 % → "close by"; otherwise "further away". (A rough cue, not a measurement.)
* Objects with the same name and direction are grouped ("2 people ahead"), ordered by importance for
  moving around (people, vehicles, animals, furniture first) and limited to six groups.
* In describe mode the four largest text regions are also read; if real text is found the user hears
  a short preview and is told to use **Read text**.

### 8.3 Text reading (PP-OCRv4)
1. **Detection (DB network):** resize so sides are multiples of 32 (min side 736, max 1600), normalise,
   predict a text-probability map. Threshold at 0.3, dilate, find contours, fit rotated rectangles,
   drop weak ones (mean probability < 0.5) and **unclip** each box by distance
   *d = A × 1.6 / L* (A = area, L = perimeter), because the network marks a shrunken text area.
2. **Crop:** perspective-warp each box to a straight line image; very tall boxes are rotated 90°.
3. **Orientation:** a small classifier detects upside-down lines (probability > 0.9 → rotate 180°).
   If most lines were upside down, the whole page was upside down and the reading order is reversed.
4. **Recognition:** resize each line to height 48 (width up to 1600), batch similar widths, run the
   recogniser (6,623-character dictionary + blank + space).
5. **CTC decoding:** take the best character per time step, merge repeats, remove blanks. Only
   English characters are allowed, so blurry English text is not read as Chinese characters.
   Missing spaces are restored when the model gave the space some probability or when two letters
   are unusually far apart in time.
6. **Reading order:** measure the typical text angle, project box centres along it, group boxes on
   the same line, sort lines top-to-bottom and words left-to-right — so tilted photos still read correctly.
7. **Speech:** lines that continue a sentence (next line starts with a small letter) are joined;
   otherwise a pause is added. Very long text is cut at 1,500 characters with a notice.

### 8.4 Colour identification
The middle 40 % of the photo is resized to 64×64 and clustered with **k-means (k = 3) in LAB colour
space**. Each cluster colour is converted to HSV and named with rules (e.g. low saturation → white/
grey/black; hue bands → red, orange, yellow, green, turquoise, blue, purple, pink; dark orange → brown;
dark red → maroon; dark saturated blue → navy). The answer mentions the biggest colour and any other
colour covering at least 20 %.

### 8.5 Photo quality
* **Brightness** = mean grey level: < 40 very dark, < 65 dim, > 235 very bright.
* **Blur** = variance of the Laplacian < 40, *but only if* the contrast (standard deviation) ≥ 20,
  so a plain wall or shirt is not wrongly called "blurry".
* Mode-specific rules: no "too bright" warning when reading (white paper is bright); no "dim" warning
  for colours (a navy shirt is dark, not necessarily dim light).
* Warnings are spoken **first**, so the user can retake the photo immediately.

### 8.6 Accessibility design
* Three full-width buttons (≥ 120 px tall), yellow on dark navy (very high contrast), 20 px base font.
* Every result goes into an `aria-live` region (announced by TalkBack/VoiceOver) and is spoken.
* Speech: Indian-English voice preferred, adjustable speed, long answers split into short chunks
  (avoids a Chrome bug that stops speech after ~15 s), "unlocked" on the first tap for iPhones.
* Keyboard shortcuts on laptops (D, R, C, P, Esc); visible focus outlines; reduced-motion support.
* Vibration feedback on Android; settings remembered on the device.

### 8.7 Deployment design
* **Phone camera without HTTPS:** browsers only allow a live camera on secure pages, but a file input
  with `capture="environment"` opens the phone camera app on plain `http://` — so phones work over
  local Wi-Fi without certificates. The live preview is offered where allowed (laptop localhost, cloud HTTPS).
* **Photo shrinking in the browser** (≤ 1600 px, JPEG 88 %) cuts uploads from several MB to ~300 KB
  and also converts iPhone HEIC photos the browser can decode.
* **Launcher checks** (Python 64-bit ≥ 3.10, packages, model checksums, free port), model warm-up,
  LAN address + QR code, Waitress server with 4 threads; Windows `.bat` and Linux `.sh` one-click scripts.
* **Security:** strict Content-Security-Policy (no outside scripts), upload size limit (20 MB),
  decompression-bomb limit, generic error messages, photos processed only in memory.
* **Cloud:** a Dockerfile for Hugging Face Spaces (free, 16 GB RAM, HTTPS).

### 8.8 Screenshots

| Phone - home | Phone - text read | Laptop - dark-photo warning |
|---|---|---|
| ![Phone home screen](screenshots/phone_home.jpg) | ![Text read from a medicine label](screenshots/phone_read_text.jpg) | ![Warning for a dark photo](screenshots/laptop_dark_photo_warning.jpg) |

## 9. Testing and Results

### 9.1 Automated tests

| Test file | What it checks | Tests |
|---|---|---:|
| `test_imaging.py` | EXIF rotation, colour modes, formats, broken/huge/tiny files, 12-MP photos | 23 |
| `test_models_and_detector.py` | Model checksums, damaged/missing files, detection, thread safety | 13 |
| `test_ocr.py` | Accuracy on clean and photo-like pages, reading order, upside-down, no-text images, CTC | 18 |
| `test_colors_scene.py` | Colour names, quality warnings, directions, distances, sentences | 41 |
| `test_assistant_api.py` | All modes, warnings order, API routes, errors (400/404/405/413/500), 4 phones at once | 33 |
| `test_launcher.py` | Launcher checks, port in use, LAN addresses, QR, real server start (LAN/local/cloud) | 12 |
| `test_frontend.py` | Real browser at phone and laptop size: layout, speech, preview, errors, webcam, QR, offline | 17 |
| **Total** | | **157 passed** |

All tests passed on Python 3.10 and 3.14 with OpenCV 5.0.0, repeated several times.

### 9.2 Results on sample photos (from `docs/TEST_CASES.md`)

| Mode | Photo | Result |
|---|---|---|
| Describe | Street scene | "I can see a bicycle ahead, close by; a truck on your right, further away; and a dog on your left, close by." |
| Describe | Same, very dark | Dark-photo warning spoken first, objects still found |
| Read | Bus sign (white on blue) | "Bus No. 21. Railway Station via Gandhi Nagar." — exact |
| Read | Medicine label (tilted, blurred) | 5/5 lines read; one capital-letter line lost its spaces ("TABLETSIP") |
| Colour | Navy shirt with white button | "navy blue" |

### 9.3 Text-reading accuracy

| Condition (4-line label) | Character error rate |
|---|---:|
| Clean, tilted ±4–6°, blurred, dim + noisy, upside down, all combined | 0.0 % – 0.8 % |
| Dense 24-line page photographed at 3000 px (read at 1600 px) | 0.1 % |

These pages were generated synthetically and photo effects were simulated, so real-world accuracy
on crumpled, glossy or curved labels will be lower.

### 9.4 Performance (2-core cloud computer)

| Task | Time |
|---|---:|
| Describe scene | 0.6 – 1.4 s |
| Read a short label | 0.8 – 1.2 s |
| Read a dense page | 4 – 8 s |
| Identify colour | ≈ 0.01 s |
| Memory | ≈ 0.3 GB after loading; up to ≈ 0.9 GB while reading a large dense page |

### 9.5 Accessibility audit
An automated **axe-core** audit (WCAG 2.0/2.1 A and AA + best practices) of the page with all panels
open and a result displayed found **0 violations** on both the phone and laptop layouts.

## 10. Limitations

1. **Not a safety device** — directions/distances come from one 2-D photo; it cannot detect steps,
   holes, traffic speed or glass doors.
2. **80 object classes only** (COCO); no stairs, doors, currency notes, or specific products.
3. **English printed text only**; no Hindi/Indian scripts or handwriting. Words in CAPITAL letters
   are sometimes joined.
4. **Colours depend on lighting** (yellow bulbs make white look cream); only the centre is analysed.
5. **Needs a laptop on the same network** (or cloud hosting). Free cloud hosting sleeps when unused.
6. **Live preview needs HTTPS** on phones; over local Wi-Fi the camera app is used instead.
7. iPhones mute web speech in Silent mode.
8. Accuracy figures come from sample and synthetic photos, not a large study with real users.

## 11. Future Scope

1. **Hindi and other Indian languages** for both reading (Devanagari OCR models) and speech.
2. **Indian currency note recognition** (fine-tune a small classifier on rupee notes).
3. **Continuous mode** on HTTPS: describe the scene every few seconds with short sound cues.
4. **On-phone version** (Android app with TensorFlow Lite / ONNX Runtime Mobile) — no laptop needed.
5. **Depth estimation** (monocular depth models) for better distance cues; door and stairs detection.
6. **Image captioning** (vision-language model) for richer descriptions, with the same safety warnings.
7. **Barcode/QR reading** to identify packaged products and medicines.
8. User studies with visually impaired people and NGOs to improve wording and priorities.

## 12. Conclusion

VisionMate shows that free, pre-trained deep-learning models, run efficiently with OpenCV on an
ordinary laptop, can give visually impaired people useful spoken information about objects, text and
colours from a phone they already own — offline and without installing an app. Careful engineering
(EXIF handling, photo-quality warnings, reading order, thread-safe models, launcher checks, a
screen-reader-friendly interface) matters as much as the models themselves. The project is honest
about its limits: it is an assistant, not a replacement for a cane, a guide dog or human help.

## 13. References

1. Z. Ge et al., *YOLOX: Exceeding YOLO Series in 2021*, arXiv:2107.08430.
2. M. Liao et al., *Real-time Scene Text Detection with Differentiable Binarization (DB)*, AAAI 2020.
3. C. Li et al., *PP-OCRv3: More Attempts for the Improvement of Ultra Lightweight OCR System*, arXiv:2206.03001; PaddleOCR (PP-OCRv4), https://github.com/PaddlePaddle/PaddleOCR
4. B. Shi et al., *An End-to-End Trainable Neural Network for Image-based Sequence Recognition (CRNN)*, arXiv:1507.05717.
5. A. Graves et al., *Connectionist Temporal Classification*, ICML 2006.
6. T.-Y. Lin et al., *Microsoft COCO: Common Objects in Context*, ECCV 2014.
7. OpenCV Model Zoo, https://github.com/opencv/opencv_zoo ; OpenCV documentation, https://docs.opencv.org
8. W3C, *Web Content Accessibility Guidelines (WCAG) 2.1*; W3C *Web Speech API*.
9. Hugging Face, *Docker Spaces* documentation, https://huggingface.co/docs/hub/spaces-sdks-docker
