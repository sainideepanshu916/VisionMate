/*
 * app.js - VisionMate in the browser (phone or laptop).
 *
 * 1. A big button is tapped  -> the phone camera opens (or the webcam frame is used).
 * 2. The photo is made smaller (faster upload over Wi-Fi) and sent to the server.
 * 3. The answer is shown in large text, announced to screen readers, and spoken
 *    with the phone's own built-in voice (Web Speech API - works offline).
 */
"use strict";

(function () {
  const MAX_UPLOAD_SIDE = 1600;          // pixels; matches the server's OCR size
  const REQUEST_TIMEOUT_MS = 90000;
  const SETTINGS_KEY = "visionmate-settings";

  const $ = (id) => document.getElementById(id);
  const ui = {
    status: $("server-status"), result: $("result"), busy: $("busy"), warnings: $("warnings"),
    repeat: $("btn-repeat"), stop: $("btn-stop"), copy: $("btn-copy"),
    previewWrap: $("preview-wrap"), preview: $("preview"),
    detailsWrap: $("details-wrap"), details: $("details"),
    camera: $("camera-input"), gallery: $("gallery-input"),
    liveSection: $("live-section"), liveToggle: $("live-toggle"), video: $("live-video"),
    speech: $("set-speech"), vibrate: $("set-vibrate"), voice: $("set-voice"),
    rate: $("set-rate"), rateValue: $("rate-value"), testVoice: $("btn-test-voice"),
    galleryButton: $("btn-gallery"),
    phoneText: $("phone-text"), phoneQr: $("phone-qr"), phoneUrls: $("phone-urls"),
    actions: Array.from(document.querySelectorAll(".action")),
  };

  const state = { mode: "describe", busy: false, lastSpeech: "", lastText: "", stream: null };
  const hasSpeech = "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;

  // ------------------------------------------------------------ settings
  function loadSettings() {
    try {
      const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) || "{}");
      if (typeof saved.speech === "boolean") ui.speech.checked = saved.speech;
      if (typeof saved.vibrate === "boolean") ui.vibrate.checked = saved.vibrate;
      if (saved.rate) ui.rate.value = saved.rate;
      state.savedVoice = saved.voice || "";
    } catch (e) { /* private mode or blocked storage: use defaults */ }
    ui.rateValue.textContent = Number(ui.rate.value).toFixed(1);
  }

  function saveSettings() {
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify({
        speech: ui.speech.checked, vibrate: ui.vibrate.checked, rate: ui.rate.value, voice: ui.voice.value,
      }));
    } catch (e) { /* ignore */ }
  }

  // --------------------------------------------------------------- speech
  function populateVoices() {
    if (!hasSpeech) return;
    const voices = speechSynthesis.getVoices().filter((v) => /^en/i.test(v.lang));
    if (!voices.length) return;
    const current = ui.voice.value || state.savedVoice;
    ui.voice.innerHTML = "";
    const fallback = document.createElement("option");
    fallback.value = ""; fallback.textContent = "Default voice";
    ui.voice.appendChild(fallback);
    voices.forEach((v) => {
      const option = document.createElement("option");
      option.value = v.voiceURI; option.textContent = `${v.name} (${v.lang})`;
      ui.voice.appendChild(option);
    });
    // Prefer Indian English, then British, then any English voice
    const preferred = voices.find((v) => v.voiceURI === current)
      || voices.find((v) => /en[-_]IN/i.test(v.lang))
      || voices.find((v) => /en[-_]GB/i.test(v.lang));
    ui.voice.value = preferred ? preferred.voiceURI : "";
  }

  function chosenVoice() {
    if (!hasSpeech || !ui.voice.value) return null;
    return speechSynthesis.getVoices().find((v) => v.voiceURI === ui.voice.value) || null;
  }

  // Desktop Chrome stops long sentences after ~15 s, so speak in short pieces.
  function splitForSpeech(text, maxLength) {
    const sentences = text.match(/[^.!?;:]+[.!?;:]*\s*/g) || [text];
    const chunks = [];
    let current = "";
    sentences.forEach((sentence) => {
      if ((current + sentence).length > maxLength && current) { chunks.push(current.trim()); current = ""; }
      while (sentence.length > maxLength) { chunks.push(sentence.slice(0, maxLength)); sentence = sentence.slice(maxLength); }
      current += sentence;
    });
    if (current.trim()) chunks.push(current.trim());
    return chunks;
  }

  function speak(text) {
    if (!hasSpeech || !ui.speech.checked || !text) return;
    speechSynthesis.cancel();
    const voice = chosenVoice();
    splitForSpeech(text, 180).forEach((chunk) => {
      const utterance = new SpeechSynthesisUtterance(chunk);
      utterance.rate = Number(ui.rate.value) || 1;
      if (voice) { utterance.voice = voice; utterance.lang = voice.lang; } else { utterance.lang = "en-IN"; }
      speechSynthesis.speak(utterance);
    });
    ui.stop.disabled = false;
  }

  // iPhones only allow speech that starts from a tap, so "unlock" it during the tap.
  function unlockSpeech() {
    if (!hasSpeech || state.speechUnlocked) return;
    try {
      const silent = new SpeechSynthesisUtterance(" ");
      silent.volume = 0;
      speechSynthesis.speak(silent);
      state.speechUnlocked = true;
    } catch (e) { /* ignore */ }
  }

  function stopSpeaking() { if (hasSpeech) speechSynthesis.cancel(); }

  function vibrate(pattern) {
    if (ui.vibrate.checked && navigator.vibrate) { try { navigator.vibrate(pattern); } catch (e) { /* ignore */ } }
  }

  // --------------------------------------------------------- showing results
  function setBusy(busy) {
    state.busy = busy;
    ui.busy.hidden = !busy;
    ui.actions.forEach((b) => { b.disabled = busy; });
    document.body.setAttribute("aria-busy", busy ? "true" : "false");
  }

  function showMessage(text, isError) {
    ui.result.textContent = text;
    ui.result.classList.toggle("error", Boolean(isError));
  }

  function showWarnings(list) {
    ui.warnings.innerHTML = "";
    (list || []).forEach((w) => { const li = document.createElement("li"); li.textContent = w; ui.warnings.appendChild(li); });
    ui.warnings.hidden = !(list && list.length);
  }

  function showError(message) {
    showMessage(message, true);
    showWarnings([]);
    state.lastSpeech = message;
    ui.repeat.disabled = false;
    speak(message);
    vibrate([80, 60, 80]);
  }

  function cell(row, text, header) {
    const td = document.createElement(header ? "th" : "td");
    td.textContent = text;
    row.appendChild(td);
  }

  function showDetails(data) {
    ui.details.innerHTML = "";
    const table = document.createElement("table");
    const head = table.insertRow();
    let rows = [];
    if (data.mode === "describe") {
      ["Object", "Where", "Distance", "Confidence"].forEach((h) => cell(head, h, true));
      rows = data.objects.map((o) => [o.name, o.direction, o.distance, `${Math.round(o.confidence * 100)}%`]);
    } else if (data.mode === "read") {
      ["Line", "Text", "Confidence"].forEach((h) => cell(head, h, true));
      rows = data.text.lines.map((l, i) => [String(i + 1), l.text, `${Math.round(l.confidence * 100)}%`]);
    } else {
      ["Colour", "Share of centre"].forEach((h) => cell(head, h, true));
      rows = data.colors.map((c) => [c.name, `${Math.round(c.share * 100)}%`]);
    }
    rows.forEach((values) => { const row = table.insertRow(); values.forEach((v) => cell(row, v, false)); });
    const timing = document.createElement("p");
    timing.className = "small";
    timing.textContent = `Light: ${data.quality.light} · Processing time: ${(data.timing_ms / 1000).toFixed(1)} s`;
    ui.details.appendChild(rows.length ? table : document.createTextNode("Nothing to list."));
    ui.details.appendChild(timing);
    ui.detailsWrap.hidden = false;
  }

  function drawPreview(bitmap, data) {
    const canvas = ui.preview;
    const width = bitmap.naturalWidth || bitmap.width;
    const height = bitmap.naturalHeight || bitmap.height;
    const scale = Math.min(1, 900 / Math.max(width, height));
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    const ctx = canvas.getContext("2d");
    ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const boxes = data.mode === "describe" ? data.objects.map((o) => ({ box: o.box, label: o.name, color: "#39ff88" }))
      : data.mode === "read" ? data.text.lines.map((l) => ({ box: l.box, label: "", color: "#ffd43b" }))
      : [{ box: [0.3, 0.3, 0.4, 0.4], label: "colour area", color: "#7cc4ff" }];
    ctx.lineWidth = Math.max(2, canvas.width / 250);
    ctx.font = `${Math.max(14, Math.round(canvas.width / 40))}px system-ui, sans-serif`;
    boxes.forEach(({ box, label, color }) => {
      const [x, y, w, h] = [box[0] * canvas.width, box[1] * canvas.height, box[2] * canvas.width, box[3] * canvas.height];
      ctx.strokeStyle = color; ctx.strokeRect(x, y, w, h);
      if (label) {
        const pad = 4, textWidth = ctx.measureText(label).width, textHeight = parseInt(ctx.font, 10);
        ctx.fillStyle = color; ctx.fillRect(x, Math.max(0, y - textHeight - pad * 2), textWidth + pad * 2, textHeight + pad * 2);
        ctx.fillStyle = "#000"; ctx.fillText(label, x + pad, Math.max(textHeight, y - pad));
      }
    });
    canvas.setAttribute("aria-label", `The last photo. ${data.speech}`);
    ui.previewWrap.hidden = false;
  }

  function showResult(data, bitmap) {
    // Read mode: show the text line by line (easier for helpers); the voice reads it as sentences.
    const count = data.mode === "read" ? data.text.lines.length : 0;
    const shown = count ? `I found ${count} line${count === 1 ? "" : "s"} of text:\n\n${data.text.full}`
      : (data.message || data.speech);
    showMessage(shown, false);
    showWarnings(data.warnings || []);
    state.lastSpeech = data.speech;
    state.lastText = data.mode === "read" && data.text.full ? data.text.full : data.speech;
    ui.repeat.disabled = false;
    ui.copy.disabled = false;
    showDetails(data);
    if (bitmap) { try { drawPreview(bitmap, data); } catch (e) { ui.previewWrap.hidden = true; } }
    speak(data.speech);
    vibrate(120);
    ui.result.focus({ preventScroll: true });
    ui.result.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  // ------------------------------------------------------ preparing the photo
  function loadAsImage(blob) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(blob);
      const img = new Image();
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error("decode")); };
      img.src = url;
    });
  }

  async function decode(blob) {
    if ("createImageBitmap" in window) {
      try { return await createImageBitmap(blob, { imageOrientation: "from-image" }); } catch (e) { /* fall back */ }
    }
    return loadAsImage(blob);       // <img> applies the phone's rotation (EXIF) automatically
  }

  function canvasToBlob(canvas) {
    return new Promise((resolve) => canvas.toBlob((b) => resolve(b), "image/jpeg", 0.88));
  }

  // Returns { upload: Blob to send, bitmap: picture for the preview (or null) }
  async function preparePhoto(file) {
    let bitmap = null;
    try { bitmap = await decode(file); } catch (e) {
      return { upload: file, bitmap: null };          // let the server try (it gives a clear error)
    }
    const width = bitmap.naturalWidth || bitmap.width;
    const height = bitmap.naturalHeight || bitmap.height;
    const scale = Math.min(1, MAX_UPLOAD_SIDE / Math.max(width, height));
    const small = scale === 1 && file.size < 2.5 * 1024 * 1024 && /image\/(jpeg|png)/.test(file.type);
    if (small) return { upload: file, bitmap };
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(width * scale);
    canvas.height = Math.round(height * scale);
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const blob = await canvasToBlob(canvas);
    return { upload: blob || file, bitmap };
  }

  // ------------------------------------------------------------- talking to server
  async function analyse(file) {
    if (state.busy) return;
    setBusy(true);
    showMessage("Analysing the photo…", false);
    speak("Analysing.");
    let prepared;
    try {
      prepared = await preparePhoto(file);
    } catch (e) {
      prepared = { upload: file, bitmap: null };
    }
    const form = new FormData();
    form.append("image", prepared.upload, "photo.jpg");
    form.append("mode", state.mode);
    const controller = "AbortController" in window ? new AbortController() : null;
    const timer = controller ? setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS) : null;
    try {
      const response = await fetch("/api/analyze", { method: "POST", body: form, signal: controller && controller.signal });
      let data = null;
      try { data = await response.json(); } catch (e) { data = null; }
      if (!response.ok || !data || data.error) {
        throw new Error((data && data.error) || `The server answered with error ${response.status}.`);
      }
      showResult(data, prepared.bitmap);
    } catch (error) {
      if (error.name === "AbortError") showError("This is taking too long. Please try again.");
      else if (error instanceof TypeError) showError("Cannot reach VisionMate. Check that the computer running it is on and on the same Wi-Fi.");
      else showError(error.message);
    } finally {
      if (timer) clearTimeout(timer);
      setBusy(false);
    }
  }

  // ------------------------------------------------------------- live webcam
  async function startLive() {
    try {
      state.stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 }, height: { ideal: 720 } }, audio: false,
      });
      ui.video.srcObject = state.stream;
      ui.video.hidden = false;
      await ui.video.play();
    } catch (e) {
      ui.liveToggle.checked = false;
      stopLive();
      showError("The camera could not be opened. Allow camera access in the browser, or take a photo instead.");
    }
  }

  function stopLive() {
    if (state.stream) state.stream.getTracks().forEach((t) => t.stop());
    state.stream = null;
    ui.video.srcObject = null;
    ui.video.hidden = true;
  }

  async function captureFrame() {
    const canvas = document.createElement("canvas");
    canvas.width = ui.video.videoWidth;
    canvas.height = ui.video.videoHeight;
    canvas.getContext("2d").drawImage(ui.video, 0, 0);
    return canvasToBlob(canvas);
  }

  // ------------------------------------------------------------- main actions
  async function start(mode) {
    if (state.busy) return;
    state.mode = mode;
    unlockSpeech();
    stopSpeaking();
    if (state.stream && ui.video.videoWidth) {
      const frame = await captureFrame();
      if (frame) { analyse(frame); return; }
    }
    ui.camera.value = "";
    ui.camera.click();              // opens the camera on phones, a file chooser on laptops
  }

  function onFileChosen(event) {
    const file = event.target.files && event.target.files[0];
    event.target.value = "";        // so the same photo can be chosen again
    if (file) analyse(file);
  }

  async function copyText() {
    try {
      await navigator.clipboard.writeText(state.lastText);
      speak("Copied.");
    } catch (e) {
      const area = document.createElement("textarea");
      area.value = state.lastText; document.body.appendChild(area); area.select();
      try { document.execCommand("copy"); speak("Copied."); } catch (err) { /* ignore */ }
      area.remove();
    }
  }

  // ------------------------------------------------------------- server info
  async function checkServer() {
    try {
      const response = await fetch("/api/health", { cache: "no-store" });
      const data = await response.json();
      if (response.ok && data.status === "ok") {
        ui.status.textContent = "● Ready"; ui.status.className = "server-status ok";
      } else {
        ui.status.textContent = "● Not set up correctly"; ui.status.className = "server-status bad";
        showError((data.problems || []).join(" ") || "VisionMate is not set up correctly.");
      }
    } catch (e) {
      ui.status.textContent = "● Offline"; ui.status.className = "server-status bad";
    }
  }

  async function loadPhoneInfo() {
    try {
      const data = await (await fetch("/api/info", { cache: "no-store" })).json();
      const isPhoneAlready = !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
      if (isPhoneAlready) {
        ui.phoneText.textContent = "You are already using VisionMate over the network. Tip: use your browser's \"Add to Home screen\" to make it feel like an app.";
        return;
      }
      if (data.lan_urls && data.lan_urls.length) {
        ui.phoneText.textContent = "Scan this QR code with your phone camera, or type one of these addresses into the phone's browser:";
        ui.phoneQr.src = "/api/qr.svg";
        ui.phoneQr.hidden = false;
        ui.phoneUrls.innerHTML = "";
        data.lan_urls.forEach((url) => {
          const li = document.createElement("li"); const a = document.createElement("a");
          a.href = url; a.textContent = url; li.appendChild(a); ui.phoneUrls.appendChild(li);
        });
        if (sessionStorageAvailable() && !sessionStorage.getItem("vm-phone-opened")) {
          $("phone-panel").open = true;
          sessionStorage.setItem("vm-phone-opened", "1");
        }
      } else {
        ui.phoneText.textContent = "Phone access is off. Start VisionMate with: python start.py (without --local), and connect this computer to Wi-Fi or a hotspot.";
      }
    } catch (e) { /* server offline: checkServer() already shows it */ }
  }

  function sessionStorageAvailable() {
    try { sessionStorage.setItem("vm-test", "1"); sessionStorage.removeItem("vm-test"); return true; } catch (e) { return false; }
  }

  // ------------------------------------------------------------------- wiring
  function init() {
    loadSettings();
    ui.actions.forEach((button) => button.addEventListener("click", () => start(button.dataset.mode)));
    ui.camera.addEventListener("change", onFileChosen);
    ui.gallery.addEventListener("change", onFileChosen);
    ui.galleryButton.addEventListener("click", () => { unlockSpeech(); ui.gallery.value = ""; ui.gallery.click(); });
    ui.repeat.addEventListener("click", () => speak(state.lastSpeech));
    ui.stop.addEventListener("click", stopSpeaking);
    ui.copy.addEventListener("click", copyText);
    ui.testVoice.addEventListener("click", () => { unlockSpeech(); speak("Hello, I am VisionMate."); });
    [ui.speech, ui.vibrate, ui.voice].forEach((el) => el.addEventListener("change", saveSettings));
    ui.rate.addEventListener("input", () => { ui.rateValue.textContent = Number(ui.rate.value).toFixed(1); saveSettings(); });

    if (hasSpeech) {
      populateVoices();
      // Voices load a moment after the page opens (especially on Chrome)
      if (typeof speechSynthesis.addEventListener === "function") {
        speechSynthesis.addEventListener("voiceschanged", populateVoices);
      } else {
        speechSynthesis.onvoiceschanged = populateVoices;
      }
    } else {
      ui.speech.checked = false; ui.speech.disabled = true; ui.testVoice.disabled = true;
      $("how-to").textContent += " (This browser cannot speak - your screen reader will read the result.)";
    }

    // Live webcam needs a "secure" page (localhost or https). Phones on Wi-Fi use the camera app instead.
    if (window.isSecureContext && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
      ui.liveSection.hidden = false;
      ui.liveToggle.addEventListener("change", () => (ui.liveToggle.checked ? startLive() : stopLive()));
    }

    document.addEventListener("keydown", (event) => {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      if (/^(INPUT|SELECT|TEXTAREA)$/.test(event.target.tagName)) return;
      const key = event.key.toLowerCase();
      if (key === "d") start("describe");
      else if (key === "r") start("read");
      else if (key === "c") start("color");
      else if (key === "p" && state.lastSpeech) speak(state.lastSpeech);
      else if (key === "escape") stopSpeaking();
    });

    checkServer();
    loadPhoneInfo();
  }

  init();
}());
