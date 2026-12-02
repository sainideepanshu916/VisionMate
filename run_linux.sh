#!/usr/bin/env bash
# ==================================================================
#  VisionMate - setup and start on Linux (Ubuntu / Debian)
#  Run:   bash run_linux.sh            (laptop + phones on the same Wi-Fi)
#         bash run_linux.sh --local    (this computer only)
# ==================================================================
cd "$(dirname "$0")" || exit 1

fail() {
    echo
    echo "ERROR: $1"
    exit 1
}

[ -f app.py ] || fail "app.py not found. Unzip the whole VisionMate.zip and run this script from that folder."
[ -f models/yolox_s_int8.onnx ] || fail "The models folder is missing. Unzip the whole VisionMate.zip again."
command -v python3 >/dev/null 2>&1 || fail "python3 not found. Run:  sudo apt install -y python3 python3-venv python3-pip"

# 1. A working virtual environment (re-created if it is broken or has no pip)
if ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
    rm -rf .venv
    echo "Creating a virtual environment in .venv - one time only ..."
    if ! python3 -m venv .venv >/dev/null 2>&1 || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
        rm -rf .venv
        fail "Could not create a virtual environment. Run:  sudo apt install -y python3-venv   then try again."
    fi
fi

# 2. Packages (fast after the first time)
echo "Checking required packages. The first time this downloads about 70 MB ..."
.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt \
    || fail "Installing packages failed. Check your internet connection and try again."

# 3. Start (start.py checks Python, the AI models and the port)
exec .venv/bin/python start.py "$@"
