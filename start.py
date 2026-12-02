"""
start.py - The easiest way to run VisionMate (also works with PyCharm's Run button).

    python start.py              laptop + phones on the same Wi-Fi (default)
    python start.py --local      this laptop only
    python start.py --port 8080  use another port
    python start.py --no-browser do not open the browser automatically
    python start.py --check      only check that everything is installed correctly
    python start.py --cloud      for cloud hosting (uses the PORT variable, no browser)

Before starting the server it checks Python, the packages, the AI model files
and the port, and prints a clear message if something is wrong.
All messages are plain ASCII so they work in every Windows console.
"""

import argparse
import importlib.util
import os
import platform
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
MIN_PYTHON = (3, 10)
REQUIRED_PACKAGES = {           # import name -> pip name
    "flask": "flask",
    "waitress": "waitress",
    "cv2": "opencv-python-headless",
    "numpy": "numpy",
    "PIL": "pillow",
    "qrcode": "qrcode",
}


def check_python():
    """Return an error message if this Python cannot run VisionMate, else None."""
    if sys.version_info < MIN_PYTHON:
        return (f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is needed, but this is "
                f"Python {platform.python_version()}. Install Python 3.12 or 3.13 from python.org.")
    if sys.maxsize <= 2 ** 32:
        return ("This is a 32-bit Python. Install the 64-bit 'Windows installer (64-bit)' "
                "of Python 3.12 or 3.13 from python.org.")
    return None


def missing_packages():
    return [pip for module, pip in REQUIRED_PACKAGES.items() if importlib.util.find_spec(module) is None]


def port_in_use(port):
    for host in ("127.0.0.1", "::1"):
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            continue
    return False


def open_browser_when_ready(url, port, timeout=90):
    def worker():
        deadline = time.time() + timeout
        while time.time() < deadline:
            if port_in_use(port):
                webbrowser.open(url)
                return
            time.sleep(0.5)
    threading.Thread(target=worker, daemon=True).start()


def can_print(text):
    """True if this console can show the characters (QR codes use block characters)."""
    encoding = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        text.encode(encoding)
        return True
    except (UnicodeEncodeError, LookupError):
        return False


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Start the VisionMate server.")
    parser.add_argument("--local", action="store_true", help="only this computer can connect")
    parser.add_argument("--port", type=int, default=None, help="port number (default 8000)")
    parser.add_argument("--no-browser", action="store_true", help="do not open a browser tab")
    parser.add_argument("--check", action="store_true", help="only check the installation")
    parser.add_argument("--cloud", action="store_true", help="cloud hosting mode (PORT variable, no browser)")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)

    problem = check_python()
    if problem:
        print("ERROR:", problem)
        return 1

    os.chdir(PROJECT_DIR)
    if str(PROJECT_DIR) not in sys.path:
        sys.path.insert(0, str(PROJECT_DIR))

    missing = missing_packages()
    if missing:
        print("ERROR: these packages are not installed:", ", ".join(missing))
        print("Install them with:")
        print(f'    "{sys.executable}" -m pip install -r requirements.txt')
        return 1

    from visionmate import __version__, config
    from visionmate.models import check_model_files

    problems = check_model_files()
    if problems:
        print("ERROR: VisionMate is not set up correctly:")
        for item in problems:
            print("   -", item)
        return 1
    if args.check:
        print(f"Python {platform.python_version()} and all packages and AI models are OK.")
        return 0

    port = args.port or int(os.environ.get("PORT", config.DEFAULT_PORT))
    if port_in_use(port):
        print(f"Port {port} is already in use. VisionMate is probably running already -")
        print(f"open http://localhost:{port} in your browser, or start another copy with:")
        print(f"    python start.py --port {port + 1}")
        return 1

    print("Loading the AI models (a few seconds) ...")
    from visionmate import assistant, network
    from visionmate.models import ModelError
    try:
        assistant.warm_up()
    except ModelError as error:
        print("ERROR:", error)
        return 1

    local_only = args.local and not args.cloud
    host = "127.0.0.1" if local_only else "0.0.0.0"
    phone_urls = [] if (local_only or args.cloud) else network.lan_urls(port)

    print("=" * 66)
    print(f" VisionMate {__version__} is running.")
    print(f" On this computer open:   http://localhost:{port}")
    if phone_urls:
        print(" On your phone (same Wi-Fi or hotspot) open:")
        for url in phone_urls:
            print(f"      {url}")
        qr = network.qr_text(phone_urls[0])
        if can_print(qr):
            print(" ...or scan this QR code with the phone camera:")
            print(qr)
        print(" If Windows asks about the firewall, tick 'Private networks' and click Allow.")
    elif not local_only and not args.cloud:
        print(" No Wi-Fi network found, so phones cannot connect right now.")
    if local_only:
        print(" Local mode: only this computer can use VisionMate.")
    print(" Keep this window open. Press Ctrl+C here to stop VisionMate.")
    print("=" * 66)

    from waitress import serve
    from app import create_app

    if not (args.no_browser or args.cloud):
        open_browser_when_ready(f"http://localhost:{port}", port)
    serve(create_app(lan_urls=phone_urls), host=host, port=port,
          threads=config.SERVER_THREADS, ident="VisionMate")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nVisionMate stopped.")
        sys.exit(0)
