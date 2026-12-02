# Deploying VisionMate — laptop and phone, step by step

| I want to… | Go to |
|---|---|
| Run it on my **Windows laptop** | [Part A](#part-a--windows-laptop-one-click) |
| Run it from **PyCharm** | [Part B](#part-b--pycharm) |
| Run it on **Ubuntu** | [Part C](#part-c--ubuntu--linux) |
| Use it from my **phone** (Android or iPhone) | [Part D](#part-d--use-it-from-your-phone) |
| Demo in **college** (Wi-Fi blocks devices) | [Part E](#part-e--college-demo-use-your-phone-hotspot) |
| Use it on the phone **without the laptop** | [Part F](#part-f--phone-anywhere-free-cloud-hosting) |
| Something went wrong | [Troubleshooting](#troubleshooting) |

**How it fits together:** the laptop runs VisionMate (the AI needs a computer). The phone simply
opens a web page from the laptop over Wi-Fi — nothing to install on the phone.

---

## Part A — Windows laptop, one click

### A1. Install Python (once)
1. Go to **https://www.python.org/downloads/**, download **Python 3.12 or 3.13 — "Windows installer (64-bit)"**.
2. Run it and **tick "Add python.exe to PATH"** (bottom of the first screen) → **Install Now**.
3. Check: Windows key → type `cmd` → Enter → `py --version` shows `Python 3.12.x` or `3.13.x`.

### A2. Unzip (once)
1. Right-click **VisionMate.zip → Properties** → tick **Unblock** if shown → **OK**.
2. Right-click the zip → **Extract All…** → `C:\Projects` → **Extract**.
3. Check that **`C:\Projects\VisionMate\app.py`** and the **`models`** folder exist.

> Avoid OneDrive-synced folders (Desktop/Documents) and `Program Files`.

### A3. Start
1. Double-click **`run_windows.bat`** (if Windows says *"Windows protected your PC"* → **More info → Run anyway**).
2. First time only: it creates a `.venv` folder and downloads ~70 MB of packages (a few minutes).
3. It checks the AI models, then shows:
   ```
   VisionMate 1.0.0 is running.
   On this computer open:   http://localhost:8000
   On your phone (same Wi-Fi or hotspot) open:
         http://192.168.1.23:8000
   ```
4. **Windows Firewall** asks about Python → tick **Private networks** → **Allow access**.
   (This is what lets the phone connect.)
5. The browser opens by itself. **Keep the black window open**; press **Ctrl + C** in it to stop.

**Laptop-only use:** double-click `run_windows_local.bat` instead (no firewall question; phones cannot connect).

### A4. Try it on the laptop
* Tick **"Use live camera preview"** to use the webcam, then press a big button (or keys **D**, **R**, **C**).
* No webcam? **Settings → Choose a saved photo instead** → pick a photo from the `samples` folder.

### A5. Run the tests (optional)
```bat
cd C:\Projects\VisionMate
.venv\Scripts\python.exe -m pytest
```
Expected: **`140 passed, 1 skipped`**. The skipped item is the 17 browser tests, which only run
when the optional `playwright` package is installed (then: **`157 passed`**):
```bat
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m playwright install chromium
```

---

## Part B — PyCharm

1. **File → Open…** → `C:\Projects\VisionMate` → **Trust Project**.
2. **File → Settings → Project → Python Interpreter → Add Interpreter → Add Local Interpreter → Virtualenv**
   * Ran `run_windows.bat` already? **Select existing** → `C:\Projects\VisionMate\.venv\Scripts\python.exe`.
   * Otherwise **Generate new** in `C:\Projects\VisionMate\.venv` with your Python 3.12/3.13.
3. Click **Install requirements** on the yellow bar, or in the **Terminal** tab: `pip install -r requirements.txt`.
4. Open **`start.py`** → click the green **▶** next to `if __name__ == "__main__":`.
   The Run window shows the phone address and a QR code; the browser opens.
   (▶ on `app.py` also works.) Stop with the red **■**.
   * Laptop only: **Run → Edit Configurations… → start → Script parameters:** `--local`
5. Tests: **Terminal** tab → `python -m pytest`.

---

## Part C — Ubuntu / Linux

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip unzip
cd ~ && unzip ~/Downloads/VisionMate.zip && cd ~/VisionMate
bash run_linux.sh            # laptop + phones
# bash run_linux.sh --local  # this computer only
```
If Ubuntu's firewall is on: `sudo ufw allow 8000/tcp`.

---

## Part D — Use it from your phone

### D1. Connect
1. Start VisionMate on the laptop (Part A, B or C). The phone and laptop must be on the
   **same Wi-Fi** — or connect the laptop to the **phone's hotspot** (Part E).
2. On the laptop page, open **📱 Open on your phone** and **scan the QR code** with the phone camera.
   Or type the address shown in the black window (e.g. `http://192.168.1.23:8000`) into the phone's browser.
   * Android: **Chrome**. iPhone: **Safari**.
   * Type `http://` exactly — not `https://`.

### D2. Use it
1. Tap **Describe scene**, **Read text** or **Identify colour**.
2. The phone's **camera app opens** → take the photo → tap **OK / Use Photo**.
3. VisionMate says *"Analysing"*, then speaks the answer (about 1–3 seconds). It also vibrates (Android).
4. **🔁 Repeat** speaks it again; **⏹ Stop** stops; **📋 Copy text** copies what was read.

### D3. Make it feel like an app
* **Android Chrome:** menu ⋮ → **Add to Home screen**.
* **iPhone Safari:** Share ⬆ → **Add to Home Screen**.

### D4. Phone tips
| Tip | Why |
|---|---|
| **iPhone: turn Silent mode off** (switch on the side / Action button) | iPhones mute web speech in Silent mode. |
| Using **TalkBack / VoiceOver**? Turn off **Settings → Speak results aloud** | Otherwise two voices talk at once; the screen reader reads the result by itself. |
| Choose a voice: **Settings → Voice** (an *English (India)* voice is chosen automatically if the phone has one) | Clearer pronunciation of Indian names. |
| Text: hold the phone **20–30 cm** away, flat and steady, in good light | Best reading accuracy. |
| The **live camera preview** option does not appear on phones over Wi-Fi | Browsers allow live camera only on secure (HTTPS) pages — the camera button works instead. With cloud hosting (Part F) the live preview works on phones too. |

---

## Part E — College demo: use your phone hotspot

College Wi-Fi usually **blocks devices from talking to each other**, so the phone cannot reach the laptop.
The reliable fix:

1. On the phone turn on **Mobile hotspot** (Android) / **Personal Hotspot** (iPhone).
2. Connect the **laptop** to that hotspot.
3. Start VisionMate on the laptop — the address shown will look like `http://192.168.43.x:8000`
   (Android) or `http://172.20.10.x:8000` (iPhone).
4. Open that address on the **same phone** (or any other phone on the hotspot).

Windows may treat the hotspot as a *Public* network and block it. Fix: **Settings → Network & internet →
Wi-Fi → (hotspot name) → Network profile type: Private**, then restart VisionMate.

VisionMate does **not** need internet — only the local connection. (Mobile data is used only if
other apps use it.)

---

## Part F — Phone anywhere: free cloud hosting

To use VisionMate on a phone **without the laptop**, host it on **Hugging Face Spaces** (free
"CPU basic": 2 CPU cores, 16 GB memory, HTTPS included). The `Dockerfile` is already included.

> Smaller free hosts with 512 MB memory (e.g. Render free) are **not enough** — VisionMate's AI
> models use about 0.6–0.9 GB while reading a full page.

1. Create a free account at **huggingface.co** → **New Space**.
2. Name it (e.g. `visionmate`), **SDK: Docker**, **Template: Blank**, hardware **CPU basic (free)**.
   Visibility: *Public* (anyone with the link can use it) or *Private* (only you, after logging in).
3. Open the Space's **Files** tab → **Add file → Upload files** → upload everything from the
   VisionMate folder **except** `.venv`, `tests`, `docs` and VisionMate's own `README.md`
   (keep the Space's README — it contains `sdk: docker`). Upload the `models`, `static`, `samples`
   and `visionmate` folders too. Commit.
4. Wait for the build (*Building* → *Running*, about 3–5 minutes). The `Dockerfile` installs the
   packages and starts `python start.py --cloud` on port 7860, which Hugging Face uses by default.
5. Open the Space link on your phone → Add to Home screen.

Notes: free Spaces **sleep when unused** — the first visit after a break takes a minute to wake up.
Photos travel over the internet to the Space (VisionMate itself still never stores them).
*This cloud setup follows Hugging Face's documented Docker method but was not tested from here;
the same `start.py --cloud` command is covered by the automated tests.*

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `'py'`/`'python' is not recognized`, or `python` opens the Microsoft Store | Reinstall Python with **Add python.exe to PATH**; turn off **Settings → Apps → Advanced app settings → App execution aliases → python.exe / python3.exe**. |
| *This is a 32-bit Python* | Install the **64-bit** installer of Python 3.12/3.13, delete `.venv`, run the `.bat` again. |
| *Installing packages failed* | Check internet; college Wi-Fi may block downloads — use a mobile hotspot for the first install. |
| *Model file is damaged or different* / *Missing model file* | The zip was not fully extracted or a file got corrupted — extract the **whole** `VisionMate.zip` again. |
| *OpenCV … is too old* | `.venv\Scripts\python.exe -m pip install -r requirements.txt` (VisionMate needs OpenCV 5). |
| *Port 8000 is already in use* | VisionMate is already running — use that window. Or `python start.py --port 8001`. |
| Phone: page does not open | Same Wi-Fi? Typed `http://` (not https)? Firewall allowed (Private)? Network profile *Private*? College Wi-Fi → use Part E. |
| Phone: *No Wi-Fi network found* in the black window | The laptop is not connected to any network — connect it to Wi-Fi or the phone hotspot, restart VisionMate. |
| Phone: *Cannot reach VisionMate* after a photo | The laptop went to sleep, VisionMate was closed, or the phone left the Wi-Fi. |
| No voice on iPhone | Turn off Silent mode; tap **⚙️ Settings → 🔊 Test voice** once. |
| No voice on Ubuntu laptop | `sudo apt install speech-dispatcher espeak-ng`, restart the browser. |
| iPhone photo: *not a photo VisionMate can read* | iPhone **Settings → Camera → Formats → Most Compatible** (JPEG instead of HEIC). |
| Reading is poor | More light, hold steady, 20–30 cm away, text filling most of the photo; flat paper. |
| First answer is slow | Normal: the first photo after starting takes a little longer. |
