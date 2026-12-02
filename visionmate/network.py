"""
network.py - Finds this computer's Wi-Fi address so a phone can connect,
and makes a QR code for it (scan it with the phone camera to open the app).
"""

import ipaddress
import socket

import qrcode
import qrcode.image.svg


def _is_usable(ip):
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return (address.version == 4 and address.is_private and not address.is_loopback
            and not address.is_link_local)


def _preference(ip):
    # Home Wi-Fi and phone hotspots usually use 192.168.x.x, then 10.x.x.x, then 172.16-31.x.x
    if ip.startswith("192.168."):
        return 0
    if ip.startswith("10."):
        return 1
    return 2


def lan_addresses():
    """Private IPv4 addresses of this computer, best guess first (may be empty)."""
    found = []
    try:
        # "Connecting" a UDP socket sends nothing; it only asks the OS which
        # network card would be used to reach the internet.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            found.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(info[4][0])
    except OSError:
        pass
    unique = []
    for ip in found:
        if _is_usable(ip) and ip not in unique:
            unique.append(ip)
    first = unique[:1]                                   # the "internet" card stays first
    return first + sorted(unique[1:], key=_preference)


def lan_urls(port):
    return [f"http://{ip}:{port}" for ip in lan_addresses()]


def qr_svg(text):
    """QR code as an SVG string (black on white)."""
    image = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathFillImage, border=2)
    return image.to_string(encoding="unicode")


def qr_text(text):
    """QR code drawn with characters for the terminal, or None if the console cannot show it."""
    code = qrcode.QRCode(border=1)
    code.add_data(text)
    code.make(fit=True)
    lines = []
    matrix = code.get_matrix()
    # two rows per text line using half-block characters
    for row in range(0, len(matrix), 2):
        top = matrix[row]
        bottom = matrix[row + 1] if row + 1 < len(matrix) else [False] * len(top)
        line = ""
        for upper, lower in zip(top, bottom):
            line += {(True, True): " ", (True, False): "▄", (False, True): "▀",
                     (False, False): "█"}[(upper, lower)]
        lines.append(line)
    return "\n".join(lines)
