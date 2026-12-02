# VisionMate — Presentation Script (about 6 minutes)

## Before you start (10 minutes earlier)
1. Turn on your **phone hotspot** and connect the laptop to it (college Wi-Fi often blocks phones).
2. Double-click `run_windows.bat`. Allow the firewall (**Private**). Wait for *VisionMate is running*.
3. On the phone, scan the QR code (laptop page → **Open on your phone**). **iPhone: Silent mode off.**
4. Put the phone volume up. Keep a **medicine strip**, a **coloured shirt/bag** and a **bottle or chair** nearby.
5. Backup: on the laptop, **Settings → Choose a saved photo** works with the `samples` folder if the camera fails.

---

## 1. The problem (40 seconds)

> "Good morning ma'am / sir. My project is **VisionMate — an AI visual assistant for visually impaired people.**
>
> For someone who cannot see, simple things are hard: reading the expiry date on a medicine strip,
> knowing which bus has arrived, choosing a shirt colour, or knowing if someone is standing in front of them.
> VisionMate lets them point a phone, tap one button, and **hear** the answer."

## 2. What it does (30 seconds) — show the phone

> "There are just three big buttons: **Describe scene, Read text, Identify colour.** The buttons are huge
> and yellow on dark blue for low-vision users, and everything works with the phone's screen reader.
> No app is installed — the phone opens a web page from my laptop over Wi-Fi."

## 3. Live demo (2 minutes)

**Describe scene** — point at a chair / bottle / a classmate:
> "It says what it sees and roughly where — *left, ahead, right* — and whether it looks close."

**Read text** — the medicine strip:
> "It finds every line of text, straightens it, even if the photo is tilted or upside down, and reads it
> in the right order."

**Identify colour** — the shirt or bag:
> "It looks at the centre of the photo and names the main colours."

**Bad photo** — cover the camera with your hand, tap Describe:
> "A blind user can't see that a photo is dark or blurry, so VisionMate **warns first**:
> *'The photo is very dark — turn on a light.'*"

Show the laptop screen:
> "For a sighted helper, the laptop shows the photo with boxes around what was found."

## 4. How it works (1 minute)

> "The phone camera takes the photo, the browser shrinks it to make the upload fast, and sends it to my
> laptop. The laptop runs three **deep-learning models** with OpenCV, completely offline:
>
> * **YOLOX** — an object detector trained on 80 everyday objects from the COCO dataset.
> * **PaddleOCR PP-OCRv4** — one network finds where the text is, one checks if it's upside down,
>   and one reads the characters using CTC decoding.
> * For colours I use **k-means clustering** and simple colour rules.
>
> Python turns the results into a short sentence, and the **phone's own voice** speaks it."

## 5. Engineering and testing (45 seconds)

> "I focused on making it work reliably on real devices:
> * phone photos are often sideways, so I apply the EXIF rotation;
> * the AI models are shared safely between several phones using locks;
> * a launcher checks Python, the packages and the model files, and shows a **QR code** for the phone;
> * on Windows I avoided a common DLL error by running everything on OpenCV.
>
> I wrote **157 automated tests**, including tests that open the page in a real browser at phone size,
> and an accessibility audit found **zero WCAG violations**."

## 6. Limits and future (30 seconds)

> "It is an **assistant, not a safety device** — it must not be used to cross roads or take medicines.
> It reads English only and knows 80 object types. In future I want to add **Hindi**, **rupee note
> recognition**, and an **offline Android app**. Thank you — I'm happy to answer questions."

---

## Likely viva questions — answers you can say out loud

**Q: Is this really AI or just rules?**
"Both. Object detection and text reading are deep-learning models — YOLOX and PaddleOCR. Turning their
output into sentences, directions and colour names is rule-based Python, which I wrote myself."

**Q: Did you train the models?**
"No, I used pre-trained models with free Apache licences — training them needs huge datasets and GPUs.
My work is the complete system around them: pre-processing, post-processing, reading order, speech,
the phone interface, deployment and testing."

**Q: How does object detection work?**
"YOLOX divides the image into grid cells at three scales. Each cell predicts a box, how likely it is to
contain an object, and scores for 80 classes. I keep confident boxes and remove duplicates with
Non-Maximum Suppression."
*Follow-up — what is NMS?* "If two boxes overlap a lot and have the same class, keep only the one with
the higher score. I use an overlap (IoU) limit of 0.45."

**Q: How is text read?**
"Three steps: a DB network marks text pixels, which I turn into boxes; each line is cut out and
straightened; a recogniser predicts a character for each small slice of the line, and CTC decoding
merges repeats and removes blanks to get the final text."

**Q: How do you know left/right and distance?**
"From the box position: the left third of the photo is 'on your left'. Distance is guessed from how big
the object looks. It's a rough cue, not a measurement — that's why there's a safety warning."

**Q: Why a web app and not an Android app?**
"A web page works on Android, iPhone and laptops without installing anything, and the AI runs on the
laptop, so even cheap phones work. An offline Android app is in my future scope."

**Q: How does the phone camera work without HTTPS?**
"Browsers block live camera streams on plain http pages, but an `<input type="file" capture>` opens
the phone's camera app, which is allowed. On the laptop (localhost) or cloud (https) I also offer a
live preview."

**Q: Does it need internet? Are photos stored?**
"No internet is needed — only the local Wi-Fi or hotspot. Photos are processed in memory and never saved."

**Q: How accurate is it?**
"On my test pages the character error rate was below one percent, even tilted, blurred or upside down.
On real crumpled labels it will be lower. Object detection found the expected objects in all sample
photos. I've listed these results and the limitations honestly in the report."

**Q: What happens with several users?**
"The server has four threads. Each AI model has a lock, so requests take turns safely. I tested four
phones sending photos at the same time — all got correct answers."
