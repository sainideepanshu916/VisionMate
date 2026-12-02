# VisionMate - Test Photos and Expected Results

Every result below was produced by running the real code. The sample photos are in the `samples/` folder, so you can repeat each test: open VisionMate on the laptop, go to **Settings > Choose a saved photo instead**, pick the mode and the photo.

> Times were measured on a small 2-core cloud computer. A normal laptop is usually as fast or faster.

## D1. Describe scene - Street with a dog, bicycle and truck

**Photo:** `samples/street_dog_bicycle.png`  
**Mode:** Describe scene

**Expected spoken result:**

> I can see a bicycle ahead, close by; a truck on your right, further away; and a dog on your left, close by.

| Object | Where | Distance | Confidence |
|---|---|---|---:|
| bicycle | ahead | close by | 96% |
| dog | on your left | close by | 92% |
| truck | on your right | further away | 84% |

Processing time: about 0.69 s

## D2. Describe scene - Same street photo, but very dark

**Photo:** `samples/too_dark.jpg`  
**Mode:** Describe scene

**Expected spoken result:**

> The photo is very dark. Turn on a light or the phone torch, then try again. I can see a bicycle ahead, close by; a bicycle on your left, close by; a truck on your right, further away; a car on your right, further away; and a dog on your left, close by.

**Warnings shown:** The photo is very dark. Turn on a light or the phone torch, then try again.

| Object | Where | Distance | Confidence |
|---|---|---|---:|
| bicycle | ahead | close by | 91% |
| car | on your right | further away | 78% |
| dog | on your left | close by | 72% |
| bicycle | on your left | close by | 60% |
| truck | on your right | further away | 57% |

Processing time: about 0.56 s

## D3. Describe scene - A medicine label (no objects, but text)

**Photo:** `samples/medicine_label.jpg`  
**Mode:** Describe scene

**Expected spoken result:**

> I could not recognise any common objects. Try moving the phone slowly or stepping back a little. There is some text in the picture. Part of it says: "Exp:09/2028 Batch:PCM2026A". Choose Read text to hear all of it.

Processing time: about 1.33 s

## R1. Read text - Medicine label, slightly tilted and blurred

**Photo:** `samples/medicine_label.jpg`  
**Mode:** Read text

**Expected spoken result:**

> I found 5 lines of text. PARACETAMOL TABLETSIP. 500 mg-10 tablets. Dose: 1 tablet every 6 hours. Do not exceed 4 tablets in 24 hours. Exp:09/2028 Batch:PCM2026A.

| Line | Text read | Confidence |
|---:|---|---:|
| 1 | `PARACETAMOL TABLETSIP` | 99% |
| 2 | `500 mg-10 tablets` | 99% |
| 3 | `Dose: 1 tablet every 6 hours.` | 96% |
| 4 | `Do not exceed 4 tablets in 24 hours.` | 98% |
| 5 | `Exp:09/2028 Batch:PCM2026A` | 96% |

Processing time: about 1.17 s

## R2. Read text - Bus sign: white text on blue

**Photo:** `samples/bus_sign.jpg`  
**Mode:** Read text

**Expected spoken result:**

> I found 3 lines of text. Bus No. 21. Railway Station via Gandhi Nagar.

| Line | Text read | Confidence |
|---:|---|---:|
| 1 | `Bus No. 21` | 100% |
| 2 | `Railway Station` | 100% |
| 3 | `via Gandhi Nagar` | 99% |

Processing time: about 0.73 s

## R3. Read text - Dark street photo with no readable text

**Photo:** `samples/too_dark.jpg`  
**Mode:** Read text

**Expected spoken result:**

> The photo is very dark. Turn on a light or the phone torch, then try again. I could not find any readable text. Hold the phone about 20 to 30 centimetres from the text, keep it steady, and make sure there is good light.

**Warnings shown:** The photo is very dark. Turn on a light or the phone torch, then try again.

Processing time: about 0.25 s

## C1. Identify colour - Dark blue shirt with a white button

**Photo:** `samples/blue_shirt.jpg`  
**Mode:** Identify colour

**Expected spoken result:**

> The middle of the picture is navy blue. The picture is quite dark - either the light is dim or the object is dark.

| Colour | Share of centre |
|---|---:|
| navy blue | 99% |
| white | 0% |
| blue | 0% |

Processing time: about 0.01 s

## C2. Identify colour - Street photo (mixed colours)

**Photo:** `samples/street_dog_bicycle.png`  
**Mode:** Identify colour

**Expected spoken result:**

> The middle of the picture is mostly olive, with some grey and brown. The light level is good.

| Colour | Share of centre |
|---|---:|
| olive | 41% |
| grey | 32% |
| brown | 27% |

Processing time: about 0.01 s

## OCR accuracy on photo-like pages

A 4-line medicine label was rendered and then changed to look like a real phone photo. **CER** = character error rate (0% = perfect). These cases are also automated tests (`tests/test_ocr.py`).

| Condition | CER | Lines found |
|---|---:|---:|
| Clean page | 0.0% | 4 / 4 |
| Tilted 4 degrees | 0.0% | 4 / 4 |
| Tilted -6 degrees | 0.0% | 4 / 4 |
| Blurred (camera shake) | 0.0% | 4 / 4 |
| Dim light + noise | 0.0% | 4 / 4 |
| Upside down (180 degrees) | 0.0% | 4 / 4 |
| Tilt + blur + noise + dim | 0.0% | 4 / 4 |

## Error handling

| Situation | Expected behaviour |
|---|---|
| Tap a button, then cancel the camera | Nothing happens; the app stays ready. |
| Upload a file that is not a photo (PDF, text) | Spoken + shown: *This file is not a photo VisionMate can read. Please send a JPG or PNG photo...* |
| iPhone HEIC photo that the browser cannot convert | Same message, with the tip: *Settings > Camera > Formats > Most Compatible*. |
| Photo larger than 20 MB | *The photo is too large (max 20 MB).* (The browser normally shrinks photos first, so this is rare.) |
| Very dark photo | Warning spoken first: *The photo is very dark. Turn on a light or the phone torch, then try again.* |
| Blurry photo | Warning: *The photo may be blurry. Hold the phone steady and try again.* |
| Plain wall / plain shirt | No false 'blurry' warning (low contrast is recognised as a plain surface). |
| Laptop switched off / phone on another Wi-Fi | *Cannot reach VisionMate. Check that the computer running it is on and on the same Wi-Fi.* |
| Analysis takes more than 90 s | *This is taking too long. Please try again.* |
| A model file is missing or damaged | `start.py` refuses to start and names the file; the page shows *Not set up correctly*. |
| VisionMate already running | `start.py`: *Port 8000 is already in use. VisionMate is probably running already...* |
| Four phones send photos at the same time | All four get correct answers (models are shared safely with locks). |

## Summary

| ID | Mode | Photo | Result (start) | Time |
|---|---|---|---|---:|
| D1 | Describe scene | `street_dog_bicycle.png` | I can see a bicycle ahead, close by; a truck on your right, further aw... | 0.69 s |
| D2 | Describe scene | `too_dark.jpg` | I can see a bicycle ahead, close by; a bicycle on your left, close by;... | 0.56 s |
| D3 | Describe scene | `medicine_label.jpg` | I could not recognise any common objects. Try moving the phone slowly ... | 1.33 s |
| R1 | Read text | `medicine_label.jpg` | I found 5 lines of text. PARACETAMOL TABLETSIP. 500 mg-10 tablets. Dos... | 1.17 s |
| R2 | Read text | `bus_sign.jpg` | I found 3 lines of text. Bus No. 21. Railway Station via Gandhi Nagar. | 0.73 s |
| R3 | Read text | `too_dark.jpg` | I could not find any readable text. Hold the phone about 20 to 30 cent... | 0.25 s |
| C1 | Identify colour | `blue_shirt.jpg` | The middle of the picture is navy blue. The picture is quite dark - ei... | 0.01 s |
| C2 | Identify colour | `street_dog_bicycle.png` | The middle of the picture is mostly olive, with some grey and brown. T... | 0.01 s |
