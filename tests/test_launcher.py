"""start.py checks, network helpers, and really starting the server."""

import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

import start
from visionmate import network

PROJECT = Path(__file__).resolve().parent.parent


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_for(url, timeout=90):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                return response.read()
        except OSError:
            time.sleep(0.5)
    return None


def test_python_is_supported():
    assert start.check_python() is None


def test_check_mode(capsys):
    assert start.main(["--check"]) == 0
    assert "OK" in capsys.readouterr().out


def test_missing_package_is_reported(monkeypatch, capsys):
    monkeypatch.setitem(start.REQUIRED_PACKAGES, "surely_not_installed_pkg", "surely-not-installed")
    assert start.main(["--check"]) == 1
    assert "surely-not-installed" in capsys.readouterr().out


def test_port_in_use_is_reported(capsys):
    with socket.socket() as blocker:
        blocker.bind(("127.0.0.1", 0))
        blocker.listen()
        port = blocker.getsockname()[1]
        assert start.main(["--no-browser", "--port", str(port)]) == 1
    assert "already in use" in capsys.readouterr().out


def test_launcher_is_plain_ascii():
    assert (PROJECT / "start.py").read_text(encoding="utf-8").isascii()


def test_qr_is_skipped_on_old_consoles(monkeypatch):
    class OldConsole:
        encoding = "cp1252"
    monkeypatch.setattr(sys, "stdout", OldConsole())
    assert start.can_print(network.qr_text("http://192.168.1.2:8000")) is False
    assert start.can_print("plain text") is True


def test_lan_addresses_are_private_ipv4():
    for ip in network.lan_addresses():
        assert network._is_usable(ip)
    assert network._is_usable("192.168.1.5") and network._is_usable("10.0.0.7")
    assert not network._is_usable("127.0.0.1") and not network._is_usable("169.254.3.4")
    assert not network._is_usable("8.8.8.8") and not network._is_usable("fe80::1")


def test_qr_code_helpers():
    assert network.qr_svg("http://192.168.1.2:8000").startswith("<svg")
    art = network.qr_text("http://192.168.1.2:8000")
    assert len(art.splitlines()) > 10


def listening_address(port):
    """Which local address is the server bound to? (Linux only - reads /proc)."""
    for line in Path("/proc/net/tcp").read_text().splitlines()[1:]:
        parts = line.split()
        ip_hex, port_hex = parts[1].split(":")
        if int(port_hex, 16) == port and parts[3] == "0A":
            return socket.inet_ntoa(bytes.fromhex(ip_hex)[::-1])
    return None


@pytest.mark.parametrize("script,extra,expected_bind", [
    ("start.py", [], "0.0.0.0"),             # default: phones on the Wi-Fi can connect
    ("start.py", ["--local"], "127.0.0.1"),   # only this computer
    ("app.py", [], "0.0.0.0"),               # PyCharm "Run app.py" works too
])
def test_server_really_starts_from_another_folder(script, extra, expected_bind, tmp_path):
    port = free_port()
    process = subprocess.Popen([sys.executable, str(PROJECT / script), "--no-browser", "--port", str(port), *extra],
                               cwd=tmp_path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        health = wait_for(f"http://127.0.0.1:{port}/api/health")
        assert health and json.loads(health)["status"] == "ok"
        assert b"VisionMate" in wait_for(f"http://127.0.0.1:{port}/")
        if Path("/proc/net/tcp").exists():
            assert listening_address(port) == expected_bind
        # a real photo through the real server
        boundary = "visionmateboundary"
        photo = (PROJECT / "samples" / "street_dog_bicycle.png").read_bytes()
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"mode\"\r\n\r\ndescribe\r\n"
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"p.png\"\r\n"
                f"Content-Type: image/png\r\n\r\n").encode() + photo + f"\r\n--{boundary}--\r\n".encode()
        request = urllib.request.Request(f"http://127.0.0.1:{port}/api/analyze", data=body, method="POST",
                                         headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(request, timeout=60) as response:
            assert "dog" in json.loads(response.read())["speech"]
    finally:
        process.terminate()
        try:
            output, _ = process.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
    assert "Traceback" not in output, output
    assert "VisionMate 1" in output


def test_cloud_mode_uses_port_variable(tmp_path):
    port = free_port()
    env = dict(__import__("os").environ, PORT=str(port))
    process = subprocess.Popen([sys.executable, str(PROJECT / "start.py"), "--cloud"], cwd=tmp_path, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        assert wait_for(f"http://127.0.0.1:{port}/api/health")
    finally:
        process.terminate()
        output, _ = process.communicate(timeout=20)
    assert "On your phone" not in output           # no LAN/QR text in the cloud
