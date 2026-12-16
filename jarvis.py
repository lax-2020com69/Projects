"""
J.A.R.V.I.S. v42 // ADVANCED AI DESKTOP ASSISTANT
-------------------------------------------------------
PyQt5 HUD + Gemini brain + Fish Audio voice + full system control (jarvis_tools.py)

pip install PyQt5 psutil requests google-genai pygame SpeechRecognition pyaudio pillow
pip install pyautogui pyperclip screen-brightness-control pycaw comtypes   (system control)

Folder layout:
    jarvis.py
    jarvis_tools.py
    .env
    assets/JARVIS_Neon_AI_Command_Emblem.webp      <- emblem used for the icon + desktop shortcut
"""

import os
import sys
import time
import math
import html
import queue
import random
import socket
import threading
import tempfile
import subprocess
import re
import datetime
from collections import deque
from pathlib import Path

import psutil
import requests

from PyQt5.QtCore import Qt, QTimer, QRectF, QPointF, pyqtSignal, QObject
from PyQt5.QtGui import (
    QPainter, QColor, QPen, QFont, QLinearGradient, QRadialGradient,
    QIcon, QPainterPath
)
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QTextEdit, QLineEdit, QMessageBox, QPushButton
)

try:
    import jarvis_tools
except Exception as _tools_error:          # tools are optional
    jarvis_tools = None
    print("jarvis_tools not loaded:", _tools_error)

# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
ASSET_DIR = BASE_DIR / "assets"
ENV_FILE = BASE_DIR / ".env"
ANCHOR = str(Path.home().anchor or "/")

# Emblem image inside the assets folder (first match wins).
EMBLEM_NAMES = (
    "JARVIS_Neon_AI_Command_Emblem.webp",
    "JARVIS_Neon_AI_Command_Emblem.png",
    "JARVIS_Neon_AI_Command_Emblem.ico",
    "jarvis_emblem.webp",
    "jarvis_emblem.png",
    "jarvis_emblem.ico",
)
EMBLEM_EXTENSIONS = (".webp", ".png", ".jpg", ".jpeg", ".ico")


def load_env():
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
FISH_API_KEY = os.getenv("FISH_API_KEY", "")
FISH_VOICE_ID = os.getenv("FISH_VOICE_ID", "")
FISH_MODEL = os.getenv("FISH_MODEL", "s1")
WEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
WEATHER_CITY = os.getenv("WEATHER_CITY", "Colombo")
SPEECH_LANG = os.getenv("SPEECH_LANG", "en-US")
WAKE_WORD = os.getenv("WAKE_WORD", "jarvis")
REQUIRE_WAKE_WORD = os.getenv("REQUIRE_WAKE_WORD", "false").lower() == "true"

# ---- Startup briefing (greeting + top world news) ---------------------------
USER_NAME = os.getenv("USER_NAME", "").strip()
if USER_NAME.lower() in ("", "user_name", "your name"):
    USER_NAME = "sir"
STARTUP_BRIEFING = os.getenv("STARTUP_BRIEFING", "true").lower() == "true"
NEWS_COUNT = int(os.getenv("NEWS_COUNT", "5") or 5)

# ---- Voice activation keys -------------------------------------------------
# Words that may sit in front of / around the wake word ("hey jarvis", "wake up jarvis").
WAKE_FILLERS = ("hey", "hi", "hello", "ok", "okay", "yo", "wake up", "activate", "wake", "up")

# Shutdown keys: the wake word must be present, plus one of these patterns.
# Matches: "shutdown jarvis", "shut down jarvis", "goodbye jarvis", "good bye jarvis",
#          "shutdown yourself jarvis", "shutdown on your self jarvis", "jarvis shut yourself down" ...
SHUTDOWN_PATTERNS = (
    r"\bshut\s*down\b",
    r"\bgood\s*bye\b",
    r"\bshut\s+(?:on\s+)?your\s*self\s+down\b",
)


def normalize_speech(text):
    """Lower-case, drop punctuation, collapse whitespace."""
    text = str(text).lower().replace("'", "").replace("\u2019", "")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def is_shutdown_command(text):
    """True when the sentence is a request for JARVIS to close itself."""
    spoken = normalize_speech(text)
    if not re.search(r"\b" + re.escape(WAKE_WORD) + r"\b", spoken):
        return False
    return any(re.search(p, spoken) for p in SHUTDOWN_PATTERNS)


def strip_wake_word(text):
    """Remove the wake word (anywhere in the sentence) plus greeting fillers around it."""
    spoken = normalize_speech(text)
    spoken = re.sub(r"\b" + re.escape(WAKE_WORD) + r"\b", " ", spoken)
    for filler in sorted(WAKE_FILLERS, key=len, reverse=True):
        spoken = re.sub(r"^\s*" + re.escape(filler) + r"\b", " ", spoken)
    return re.sub(r"\s+", " ", spoken).strip()

SYSTEM_PROMPT = """
You are J.A.R.V.I.S., an intelligent desktop AI assistant.
You are professional, helpful, witty and concise.
Respond naturally in short spoken-friendly sentences.
Use the provided live system information when relevant.
Call the user sir occasionally.
You can control the computer and fetch online data with your tools.
Use a tool whenever the user asks for an action, and report only what the tool actually returned.
Never pretend that you have performed an action you have not performed.
"""

# ============================================================
# THEME
# ============================================================

CYAN = QColor(30, 205, 255)
BLUE = QColor(30, 120, 255)
GREEN = QColor(45, 235, 130)
RED = QColor(255, 70, 80)
ORANGE = QColor(255, 175, 45)
TEXT = QColor(215, 238, 252)
DIM = QColor(105, 150, 178)
BORDER = QColor(25, 110, 155)

FONT = "Segoe UI"
MONO = "Consolas"


def alpha(color, a):
    c = QColor(color)
    c.setAlpha(a)
    return c


def make_font(size=8.0, bold=False, mono=False, spacing=0.0):
    f = QFont(MONO if mono else FONT)
    f.setPointSizeF(size)
    f.setBold(bold)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


def txt(p, rect, text, size=8.0, color=TEXT, bold=False,
        align=Qt.AlignLeft | Qt.AlignVCenter, mono=False, spacing=0.0):
    p.setFont(make_font(size, bold, mono, spacing))
    p.setPen(color)
    p.drawText(QRectF(rect), int(align), text)


def R(x, y, w, h):
    return QRectF(x, y, w, h)


BTN_STYLE = """
QPushButton {
    background: rgba(30,205,255,35); color: #d7eefc;
    border: 1px solid rgba(30,205,255,150); border-radius: 4px;
    padding: 4px 8px; font-family: 'Segoe UI Symbol','Segoe UI';
    font-size: 9pt; font-weight: bold;
}
QPushButton:hover   { background: rgba(30,205,255,90); }
QPushButton:pressed { background: rgba(30,205,255,150); }
"""


def hud_button(text, tip="", min_w=0):
    b = QPushButton(text)
    b.setStyleSheet(BTN_STYLE)
    b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.setFocusPolicy(Qt.NoFocus)          # don't steal focus from the CLI input
    if min_w:
        b.setMinimumWidth(min_w)
    return b


# ============================================================
# DRAWING HELPERS
# ============================================================

def donut(p, cx, cy, r, value, color, text, size=8.5):
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(alpha(color, 45), 4))
    p.drawEllipse(QPointF(cx, cy), r, r)
    pen = QPen(color, 4)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    span = -int(max(0, min(100, value)) / 100 * 360 * 16)
    p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), 90 * 16, span)
    txt(p, R(cx - r, cy - r, 2 * r, 2 * r), text, size, TEXT, True, Qt.AlignCenter)


def segbar(p, x, y, w, h, value, color, segs=18):
    gap = 2
    sw = (w - gap * (segs - 1)) / segs
    on = int(round(max(0, min(100, value)) / 100 * segs))
    p.setPen(Qt.NoPen)
    for i in range(segs):
        c = color
        if i >= segs * 0.8:
            c = ORANGE
        p.setBrush(c if i < on else alpha(color, 38))
        p.drawRect(QRectF(x + i * (sw + gap), y, sw, h))


def spark(p, rect, vals, color, lo=None, hi=None, fill=True):
    vals = list(vals)
    if len(vals) < 2:
        return
    lo = min(vals) if lo is None else lo
    hi = max(vals) if hi is None else hi
    if hi - lo < 1e-6:
        hi = lo + 1
    n = len(vals)
    pts = [
        QPointF(rect.left() + rect.width() * i / (n - 1),
                rect.bottom() - rect.height() * (max(lo, min(hi, v)) - lo) / (hi - lo))
        for i, v in enumerate(vals)
    ]
    path = QPainterPath(pts[0])
    for q in pts[1:]:
        path.lineTo(q)
    if fill:
        area = QPainterPath(path)
        area.lineTo(rect.right(), rect.bottom())
        area.lineTo(rect.left(), rect.bottom())
        area.closeSubpath()
        g = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        g.setColorAt(0, alpha(color, 110))
        g.setColorAt(1, alpha(color, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawPath(area)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(color, 1.6))
    p.drawPath(path)


def icon(p, kind, r, color, fill=None):
    """Tiny vector icons drawn with QPainter."""
    p.save()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(color, 1.5))
    x, y, w, h = r.x(), r.y(), r.width(), r.height()
    cx, cy = r.center().x(), r.center().y()

    if kind == "mic":
        p.drawRoundedRect(R(cx - w * .14, y + h * .12, w * .28, h * .44), w * .14, w * .14)
        p.drawArc(R(cx - w * .26, y + h * .28, w * .52, h * .42), 180 * 16, 180 * 16)
        p.drawLine(QPointF(cx, y + h * .70), QPointF(cx, y + h * .86))
        p.drawLine(QPointF(cx - w * .14, y + h * .86), QPointF(cx + w * .14, y + h * .86))

    elif kind == "brain":
        path = QPainterPath()
        path.addEllipse(R(x + w * .10, y + h * .25, w * .42, h * .50))
        path.addEllipse(R(x + w * .48, y + h * .25, w * .42, h * .50))
        path.addEllipse(R(x + w * .28, y + h * .10, w * .44, h * .42))
        path.addEllipse(R(x + w * .28, y + h * .48, w * .44, h * .38))
        p.setBrush(alpha(color, 70))
        p.drawPath(path.simplified())
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(cx, y + h * .22), QPointF(cx, y + h * .78))
        p.drawArc(R(x + w * .22, y + h * .34, w * .26, h * .22), 0, 180 * 16)
        p.drawArc(R(x + w * .52, y + h * .50, w * .26, h * .22), 180 * 16, 180 * 16)

    elif kind == "wave":
        hs = [.25, .5, .85, .55, .95, .5, .8, .4, .25]
        step = w / (len(hs) + 1)
        for i, v in enumerate(hs):
            xx = x + step * (i + 1)
            p.drawLine(QPointF(xx, cy - h * v * .38), QPointF(xx, cy + h * v * .38))

    elif kind == "sun":
        p.setBrush(color)
        p.drawEllipse(QPointF(cx, cy), w * .20, w * .20)
        for i in range(8):
            a = math.radians(i * 45)
            p.drawLine(QPointF(cx + math.cos(a) * w * .30, cy + math.sin(a) * w * .30),
                       QPointF(cx + math.cos(a) * w * .45, cy + math.sin(a) * w * .45))

    elif kind == "cloud":
        path = QPainterPath()
        path.addEllipse(R(x + w * .08, y + h * .42, w * .38, h * .36))
        path.addEllipse(R(x + w * .30, y + h * .22, w * .42, h * .50))
        path.addEllipse(R(x + w * .55, y + h * .42, w * .38, h * .36))
        path.addRect(R(x + w * .25, y + h * .55, w * .50, h * .23))
        p.setBrush(alpha(color, 60))
        p.drawPath(path.simplified())

    elif kind == "ssd":
        p.setBrush(alpha(color, 40))
        p.drawRoundedRect(R(x + 1, y + 1, w - 2, h - 2), 3, 3)
        txt(p, R(x, y, w, h), "SSD", 6.5, color, True, Qt.AlignCenter)

    elif kind == "sat":
        poly = QPainterPath()
        poly.moveTo(cx, cy + h * .18)
        poly.lineTo(x + w * .92, cy + h * .38)
        poly.lineTo(cx, cy + h * .58)
        poly.lineTo(x + w * .08, cy + h * .38)
        poly.closeSubpath()
        p.setBrush(alpha(color, 45))
        p.drawPath(poly)
        p.setBrush(Qt.NoBrush)
        p.drawArc(R(cx - w * .26, cy - h * .38, w * .52, h * .56), 200 * 16, 150 * 16)
        p.drawLine(QPointF(cx, cy - h * .12), QPointF(cx + w * .16, cy - h * .38))
        p.drawLine(QPointF(cx, cy + h * .18), QPointF(cx, cy - h * .06))

    elif kind == "globe":
        p.drawEllipse(r.adjusted(1, 1, -1, -1))
        p.drawEllipse(R(cx - w * .18, y + 1, w * .36, h - 2))
        p.drawLine(QPointF(x + 1, cy), QPointF(x + w - 1, cy))

    elif kind == "check":
        p.drawEllipse(r.adjusted(1, 1, -1, -1))
        p.setPen(QPen(color, 2))
        p.drawLine(QPointF(x + w * .28, cy), QPointF(x + w * .45, cy + h * .18))
        p.drawLine(QPointF(x + w * .45, cy + h * .18), QPointF(x + w * .74, cy - h * .20))

    elif kind == "folder":
        p.drawRoundedRect(R(x + w * .1, y + h * .25, w * .8, h * .55), 2, 2)
        p.drawLine(QPointF(x + w * .1, y + h * .25), QPointF(x + w * .35, y + h * .25))
        p.drawLine(QPointF(x + w * .35, y + h * .25), QPointF(x + w * .42, y + h * .15))
        p.drawLine(QPointF(x + w * .42, y + h * .15), QPointF(x + w * .55, y + h * .15))

    elif kind == "terminal":
        p.drawRoundedRect(R(x + w * .08, y + h * .18, w * .84, h * .64), 2, 2)
        p.drawLine(QPointF(x + w * .22, cy - h * .12), QPointF(x + w * .38, cy))
        p.drawLine(QPointF(x + w * .38, cy), QPointF(x + w * .22, cy + h * .12))
        p.drawLine(QPointF(x + w * .46, cy + h * .14), QPointF(x + w * .66, cy + h * .14))

    elif kind == "chart":
        for i, v in enumerate([.35, .55, .8]):
            p.drawRect(R(x + w * (.15 + i * .26), y + h * (.85 - v * .7), w * .16, h * v * .7))
        p.drawLine(QPointF(x + w * .1, y + h * .8), QPointF(x + w * .9, y + h * .2))

    elif kind == "browser":
        p.drawRoundedRect(R(x + w * .08, y + h * .18, w * .84, h * .64), 2, 2)
        p.drawLine(QPointF(x + w * .08, y + h * .36), QPointF(x + w * .92, y + h * .36))
        p.drawEllipse(QPointF(x + w * .2, y + h * .27), 1, 1)

    elif kind == "log":
        p.drawRoundedRect(R(x + w * .08, y + h * .18, w * .84, h * .64), 2, 2)
        pts = [(.16, .55), (.36, .55), (.44, .32), (.56, .72), (.64, .5), (.84, .5)]
        for a, b in zip(pts, pts[1:]):
            p.drawLine(QPointF(x + w * a[0], y + h * a[1]), QPointF(x + w * b[0], y + h * b[1]))

    elif kind == "chip":
        p.drawRect(R(x + w * .25, y + h * .25, w * .5, h * .5))
        for i in range(3):
            o = .32 + i * .18
            p.drawLine(QPointF(x + w * o, y + h * .1), QPointF(x + w * o, y + h * .25))
            p.drawLine(QPointF(x + w * o, y + h * .75), QPointF(x + w * o, y + h * .9))

    elif kind == "signal":
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        for i in range(5):
            bh = h * (.22 + i * .17)
            p.drawRect(R(x + i * (w / 5.0) + 1, y + h - bh, w / 5.0 - 3, bh))

    p.restore()


# ============================================================
# SIGNAL BUS
# ============================================================

class EventBus(QObject):
    log = pyqtSignal(str)
    state = pyqtSignal(str)
    weather = pyqtSignal(dict)
    telemetry = pyqtSignal(dict)
    microphone_error = pyqtSignal(str)
    confirm = pyqtSignal(str)
    quit_requested = pyqtSignal()
    # Names used by jarvis_tools.py (confirmation dialog + logging)
    confirm_requested = pyqtSignal(str)
    log_requested = pyqtSignal(str)


# ============================================================
# TELEMETRY WORKER  (runs in background thread)
# ============================================================

def foreground_window():
    if os.name != "nt":
        return None, ""
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        return pid.value, buf.value
    except Exception:
        return None, ""


def process_kind(name):
    n = name.lower()
    if any(k in n for k in ("cmd", "powershell", "terminal", "wt", "bash", "conhost")):
        return "terminal"
    if any(k in n for k in ("chrome", "edge", "firefox", "brave", "opera", "safari")):
        return "browser"
    if any(k in n for k in ("python", "code", "pycharm", "idea", "explorer", "finder")):
        return "folder"
    if any(k in n for k in ("excel", "tableau", "powerbi", "matlab")):
        return "chart"
    return "log"


class TelemetryWorker(threading.Thread):

    def __init__(self, bus):
        super().__init__(daemon=True)
        self.bus = bus
        self.running = True
        self.last_t = time.time()
        self.last_net = psutil.net_io_counters()
        self.last_disk = psutil.disk_io_counters()
        self.ping_log = deque(maxlen=40)
        self.h = {k: deque([0] * 60, maxlen=60) for k in ("cpu", "ram", "ping", "ctemp", "gtemp")}
        self.gpu_temp = None
        self.tick = 0
        psutil.cpu_percent(percpu=True)

    def stop(self):
        self.running = False

    def run(self):
        while self.running:
            started = time.time()
            try:
                self.bus.telemetry.emit(self.collect())
            except Exception:
                pass
            time.sleep(max(0.05, 1.0 - (time.time() - started)))

    # ---------------- sensors ----------------

    def cpu_temp(self, load):
        try:
            if hasattr(psutil, "sensors_temperatures"):
                for key, entries in psutil.sensors_temperatures().items():
                    if key in ("coretemp", "k10temp", "cpu_thermal", "acpitz", "zenpower") and entries:
                        return entries[0].current, False
        except Exception:
            pass
        try:
            import wmi
            w = wmi.WMI(namespace="root\\wmi")
            raw = w.MSAcpi_ThermalZoneTemperature()[0].CurrentTemperature
            return raw / 10.0 - 273.15, False
        except Exception:
            pass
        return 34 + load * 0.35, True                # estimate when no sensor is exposed

    def read_gpu_temp(self):
        try:
            flags = 0x08000000 if os.name == "nt" else 0
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                capture_output=True, text=True, timeout=2, creationflags=flags
            ).stdout.strip().splitlines()
            return float(out[0]) if out else None
        except Exception:
            return None

    def ping(self):
        t = time.time()
        try:
            socket.create_connection(("1.1.1.1", 443), timeout=1.0).close()
            ms = (time.time() - t) * 1000
        except OSError:
            ms = None
        self.ping_log.append(ms)
        return ms

    def processes(self):
        fg_pid, fg_title = foreground_window()
        groups = {}
        for pr in psutil.process_iter(["pid", "name", "memory_info", "status"]):
            try:
                name = pr.info["name"] or "Unknown"
                rss = pr.info["memory_info"].rss if pr.info["memory_info"] else 0
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            g = groups.setdefault(name, {"name": name, "rss": 0, "count": 0,
                                         "pid": pr.info["pid"], "status": pr.info["status"],
                                         "active": False, "title": ""})
            g["rss"] += rss
            g["count"] += 1
            if pr.info["pid"] == fg_pid:
                g["active"] = True
                g["title"] = fg_title
        ordered = sorted(groups.values(), key=lambda g: (not g["active"], -g["rss"]))
        cards = []
        for g in ordered[:5]:
            mb = g["rss"] / 2 ** 20
            cards.append({
                "name": g["name"].replace(".exe", "").upper(),
                "sub": (g["title"][:38] if g["title"] else f"PID {g['pid']}  //  {g['count']} PROCESS"),
                "ram": f"{mb / 1024:.1f} GB" if mb >= 1024 else f"{mb:.0f} MB",
                "status": "ACTIVE" if g["active"] else ("RUNNING" if g["status"] == "running" else "IDLE"),
                "active": g["active"],
                "kind": process_kind(g["name"]),
            })
        return cards

    # ---------------- collect ----------------

    def collect(self):
        now = time.time()
        dt = max(now - self.last_t, 0.001)
        self.last_t = now
        self.tick += 1

        cores = psutil.cpu_percent(percpu=True)
        cpu = sum(cores) / max(1, len(cores))
        freq = psutil.cpu_freq()
        ghz = (freq.current / 1000.0) if freq else 0.0
        vm = psutil.virtual_memory()
        disk = psutil.disk_usage(ANCHOR)

        net = psutil.net_io_counters()
        down = (net.bytes_recv - self.last_net.bytes_recv) * 8 / dt / 1e6
        up = (net.bytes_sent - self.last_net.bytes_sent) * 8 / dt / 1e6
        self.last_net = net

        read = write = 0.0
        dio = psutil.disk_io_counters()
        if dio and self.last_disk:
            read = (dio.read_bytes - self.last_disk.read_bytes) / dt / 2 ** 20
            write = (dio.write_bytes - self.last_disk.write_bytes) / dt / 2 ** 20
        self.last_disk = dio

        ms = self.ping()
        valid = [x for x in self.ping_log if x is not None]
        loss = 100.0 * sum(1 for x in self.ping_log if x is None) / max(1, len(self.ping_log))

        ctemp, estimated = self.cpu_temp(cpu)
        if self.tick % 3 == 1:
            self.gpu_temp = self.read_gpu_temp()

        self.h["cpu"].append(cpu)
        self.h["ram"].append(vm.percent)
        self.h["ping"].append(ms if ms is not None else (valid[-1] if valid else 0))
        self.h["ctemp"].append(ctemp)
        self.h["gtemp"].append(self.gpu_temp if self.gpu_temp is not None else 0)

        return {
            "cores": cores, "cpu": cpu, "ghz": ghz,
            "ram_pct": vm.percent, "ram_used": vm.used / 2 ** 30, "ram_total": vm.total / 2 ** 30,
            "disk_pct": disk.percent, "disk_free": disk.free / 2 ** 30,
            "read": read, "write": write,
            "ctemp": ctemp, "ctemp_est": estimated, "gtemp": self.gpu_temp,
            "ping": ms, "down": down, "up": up, "loss": loss, "online": ms is not None,
            "procs": self.processes(),
            "h_cpu": list(self.h["cpu"]), "h_ram": list(self.h["ram"]),
            "h_ping": list(self.h["ping"]), "h_ctemp": list(self.h["ctemp"]),
            "h_gtemp": list(self.h["gtemp"]),
        }


# ============================================================
# AI ASSISTANT
# ============================================================

class Assistant:

    def __init__(self, bus, context_function):
        self.bus = bus
        self.context = context_function
        self.messages = queue.Queue()
        self.client = None
        self.chat = None
        self.mixer = None
        self.mic_enabled = False
        self.busy = False
        self.running = True
        self.ai_ready = threading.Event()
        self.mic_ready = threading.Event()
        self.ai_online = False
        self.shutting_down = False

    def start(self):
        threading.Thread(target=self.initialize_ai, daemon=True).start()
        threading.Thread(target=self.brain, daemon=True).start()
        threading.Thread(target=self.microphone, daemon=True).start()
        threading.Thread(target=self.greet, daemon=True).start()

    def say(self, text):
        """Log a line from JARVIS and speak it (if voice output is configured)."""
        self.bus.log.emit("[JARVIS] " + text)
        if FISH_API_KEY and self.running and not self.shutting_down:
            self.bus.state.emit("SPEAKING")
            self.speak(text)

    def greet(self):
        """Startup briefing: greet the user, then read out the top world headlines."""
        if not STARTUP_BRIEFING:
            return
        # Let the microphone finish calibrating first, so it doesn't learn our own voice.
        self.mic_ready.wait(timeout=10)

        headlines = []
        error_box = []

        def fetch():
            try:
                if jarvis_tools:
                    headlines.extend(jarvis_tools.fetch_world_headlines(NEWS_COUNT))
            except Exception as error:
                error_box.append(error)

        fetcher = threading.Thread(target=fetch, daemon=True)
        fetcher.start()                     # fetch news while the greeting is spoken

        self.busy = True
        try:
            hour = datetime.datetime.now().hour
            part = "morning" if hour < 12 else ("afternoon" if hour < 18 else "evening")
            self.say(f"Good {part}, {USER_NAME}. J.A.R.V.I.S. is online and all systems are operational.")

            fetcher.join(timeout=15)
            if headlines:
                ordinals = ["First", "Second", "Third", "Fourth", "Fifth", "Sixth",
                            "Seventh", "Eighth", "Ninth", "Tenth"]
                lines = []
                for i, title in enumerate(headlines):
                    clean = title.rsplit(" - ", 1)[0].strip()      # drop the "- Source" suffix
                    lines.append(f"{ordinals[i] if i < len(ordinals) else 'Next'}: {clean}.")
                self.say(f"Here are the top world headlines, {USER_NAME}. " + " ".join(lines))
            else:
                if error_box:
                    self.bus.log.emit(f"[WARN] World news: {error_box[0]}")
                self.say(f"I could not reach the news service just now, {USER_NAME}.")
        except Exception as error:
            self.bus.log.emit(f"[ERR] Startup briefing: {error}")
        finally:
            if not self.shutting_down:
                self.busy = False
                self.bus.state.emit("LISTENING" if self.mic_enabled else "IDLE")

    def initialize_ai(self):
        if not GEMINI_API_KEY:
            self.bus.log.emit("[WARN] Gemini API key is missing.")
            self.ai_ready.set()
            return
        try:
            from google import genai
            from google.genai import types

            self.client = genai.Client(api_key=GEMINI_API_KEY)
            tools = list(jarvis_tools.TOOLS) if jarvis_tools and jarvis_tools.TOOLS else None
            self.chat = self.client.chats.create(
                model=GEMINI_MODEL,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    tools=tools
                )
            )
            self.ai_online = True
            n = len(tools) if tools else 0
            self.bus.log.emit(f"[INFO] Gemini neural core connected. {n} system tools loaded.")
        except Exception as error:
            self.bus.log.emit(f"[ERR] Gemini initialization: {error}")
        finally:
            self.ai_ready.set()

    def submit(self, message):
        if message.strip():
            if is_shutdown_command(message):
                threading.Thread(target=self.shutdown_self, args=(message.strip(),),
                                 daemon=True).start()
                return
            self.messages.put(message.strip())

    def shutdown_self(self, message):
        """Say goodbye and close JARVIS itself (no AI round-trip needed)."""
        if getattr(self, "shutting_down", False):
            return
        self.shutting_down = True
        self.busy = True
        self.bus.log.emit("[USER] " + message)
        farewell = "Goodbye, sir. Shutting down."
        self.bus.log.emit("[JARVIS] " + farewell)
        if FISH_API_KEY:
            self.bus.state.emit("SPEAKING")
            self.speak(farewell)
        self.bus.log.emit("[INFO] JARVIS shutting down.")
        self.bus.quit_requested.emit()

    def brain(self):
        while self.running:
            try:
                message = self.messages.get(timeout=0.5)
            except queue.Empty:
                continue

            self.busy = True
            self.bus.log.emit("[USER] " + message)
            self.bus.state.emit("THINKING")
            self.ai_ready.wait()

            try:
                if self.chat is None:
                    reply = ("My Gemini neural core is not connected, sir. "
                             "Please check the API configuration.")
                else:
                    prompt = f"[LIVE SYSTEM CONTEXT]\n{self.context()}\n\n[USER MESSAGE]\n{message}\n"
                    response = self.chat.send_message(prompt)
                    reply = (getattr(response, "text", "") or "").strip()
                    if not reply:
                        reply = "I could not generate a response, sir."
            except Exception as error:
                reply = "I am having trouble reaching my neural core, sir."
                self.bus.log.emit(f"[ERR] Gemini request: {error}")

            self.bus.log.emit("[JARVIS] " + reply)

            if FISH_API_KEY:
                self.bus.state.emit("SPEAKING")
                self.speak(reply)
            else:
                self.bus.log.emit("[WARN] Voice output disabled. Configure Fish Audio.")

            self.busy = False
            self.bus.state.emit("LISTENING" if self.mic_enabled else "IDLE")

    def speak(self, message):
        try:
            import pygame
            if self.mixer is None:
                pygame.mixer.init()
                self.mixer = pygame.mixer

            payload = {"text": message, "format": "mp3", "mp3_bitrate": 128}
            if FISH_VOICE_ID:
                payload["reference_id"] = FISH_VOICE_ID

            response = requests.post(
                "https://api.fish.audio/v1/tts",
                headers={"Authorization": f"Bearer {FISH_API_KEY}",
                         "Content-Type": "application/json",
                         "model": FISH_MODEL},
                json=payload, timeout=60
            )
            if response.status_code == 401:
                self.bus.log.emit("[ERR] Fish Audio 401: invalid or unauthorized API key.")
                return
            response.raise_for_status()

            audio_file = Path(tempfile.gettempdir()) / f"jarvis_{int(time.time() * 1000)}.mp3"
            audio_file.write_bytes(response.content)

            self.mixer.music.load(str(audio_file))
            self.mixer.music.play()
            while self.mixer.music.get_busy() and self.running:
                time.sleep(0.08)
            self.mixer.music.unload()
            audio_file.unlink(missing_ok=True)
        except Exception as error:
            self.bus.log.emit(f"[ERR] Fish Audio: {error}")

    def microphone(self):
        try:
            import speech_recognition as sr
            self.bus.log.emit("[INFO] Speech recognition engine initialized.")
        except Exception as error:
            self.bus.microphone_error.emit(f"SpeechRecognition unavailable: {error}")
            self.mic_ready.set()
            return

        try:
            recognizer = sr.Recognizer()
            recognizer.dynamic_energy_threshold = True
            microphone = sr.Microphone()
            with microphone as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.8)
            self.bus.log.emit("[INFO] Microphone ready.")
            self.mic_ready.set()
        except Exception as error:
            self.bus.microphone_error.emit(f"Microphone initialization failed: {error}")
            self.mic_ready.set()
            return

        while self.running:
            if not self.mic_enabled or self.busy:
                time.sleep(0.2)
                continue
            try:
                with microphone as source:
                    audio = recognizer.listen(source, timeout=2, phrase_time_limit=10)
                spoken = recognizer.recognize_google(audio, language=SPEECH_LANG)

                # Shutdown keys always work, wake-word mode or not.
                if is_shutdown_command(spoken):
                    self.submit(spoken)
                    continue

                if REQUIRE_WAKE_WORD:
                    if WAKE_WORD not in spoken.lower():
                        continue
                    spoken = strip_wake_word(spoken)
                    if not spoken:
                        spoken = "Are you there?"
                self.submit(spoken)
            except sr.WaitTimeoutError:
                continue
            except sr.UnknownValueError:
                continue
            except Exception as error:
                self.bus.log.emit(f"[WARN] Microphone: {error}")
                time.sleep(0.5)

    def stop(self):
        self.running = False


# ============================================================
# PANEL BASE
# ============================================================

class Panel(QWidget):
    """Glass panel with title bar and hamburger icon."""

    def __init__(self, title):
        super().__init__()
        self.title = title
        self.data = {}
        self.setMinimumSize(200, 90)

    def set_data(self, data):
        self.data = data
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(14, 46, 70, 190))
        g.setColorAt(1, QColor(7, 24, 40, 210))
        p.setBrush(g)
        p.setPen(QPen(alpha(CYAN, 100), 1))
        p.drawRoundedRect(r, 5, 5)

        p.setPen(QPen(alpha(CYAN, 190), 1.6))
        p.drawLine(QPointF(r.left() + 8, r.top()), QPointF(r.left() + 70, r.top()))

        txt(p, R(14, 5, r.width() - 50, 24), self.title, 7.5, TEXT, True, spacing=1.0)

        p.setPen(QPen(DIM, 1.2))
        for i in range(3):
            yy = r.top() + 11 + i * 4
            p.drawLine(QPointF(r.right() - 22, yy), QPointF(r.right() - 11, yy))

        p.setPen(QPen(alpha(CYAN, 45), 1))
        p.drawLine(QPointF(r.left() + 10, r.top() + 30), QPointF(r.right() - 10, r.top() + 30))

        self.paint_content(p, R(r.left() + 12, r.top() + 35, r.width() - 24, r.height() - 42))

    def paint_content(self, p, r):
        pass


# ============================================================
# SYSTEM TELEMETRY PANEL
# ============================================================

class TelemetryPanel(Panel):

    def __init__(self):
        super().__init__("SYSTEM TELEMETRY")
        self.setMinimumHeight(300)

    @staticmethod
    def group(values, n):
        if not values:
            return [0] * n
        size = max(1, len(values) // n)
        out = []
        for i in range(n):
            chunk = values[i * size:(i + 1) * size] if i < n - 1 else values[i * size:]
            out.append(sum(chunk) / len(chunk) if chunk else 0)
        return out

    def paint_content(self, p, r):
        d = self.data
        h = r.height()
        spans = [(0.0, 0.31), (0.31, 0.22), (0.53, 0.25), (0.78, 0.22)]
        for i, (a, b) in enumerate(spans):
            sr = R(r.x(), r.y() + h * a, r.width(), h * b)
            if i > 0:
                p.setPen(QPen(alpha(CYAN, 40), 1))
                p.drawLine(QPointF(sr.left(), sr.top()), QPointF(sr.right(), sr.top()))
            sr = sr.adjusted(0, 3, 0, -2)
            [self.cpu, self.ram, self.storage, self.thermal][i](p, sr, d)

    def cpu(self, p, sr, d):
        w = sr.width()
        txt(p, R(sr.x(), sr.y(), w * .5, 14), "CPU USAGE", 7.5, TEXT, True)
        groups = self.group(d.get("cores", []), 4)
        bx, bw = sr.x() + w * .10, w * .40
        ry = sr.y() + 17
        rh = (sr.height() - 19) / 4
        for i, v in enumerate(groups):
            y = ry + i * rh
            txt(p, R(sr.x(), y, w * .10, rh), "CPU" if i == 0 else f"CR{i}", 5.8, DIM)
            segbar(p, bx, y + rh * .28, bw, max(3, rh * .44), v, CYAN, 18)
        gx = bx + bw + 8
        txt(p, R(gx, sr.y() + 10, w * .26, 11), "CLOCK SPEED", 5.5, DIM)
        txt(p, R(gx, sr.y() + 22, w * .26, 15), f"{d.get('ghz', 0):.1f} GHz", 8, TEXT, True)
        rr = min(21, sr.height() * .36)
        donut(p, sr.right() - rr - 2, sr.center().y() + 4, rr, d.get("cpu", 0), CYAN,
              f"{d.get('cpu', 0):.0f}%")

    def ram(self, p, sr, d):
        w = sr.width()
        txt(p, R(sr.x(), sr.y(), w * .5, 14), "RAM CAPACITY", 7.5, TEXT, True)
        txt(p, R(sr.x() + w * .38, sr.y(), w * .32, 14),
            f"{d.get('ram_used', 0):.1f} GB / {d.get('ram_total', 0):.0f} GB", 6.2, TEXT, False,
            Qt.AlignRight | Qt.AlignVCenter)
        spark(p, R(sr.x(), sr.y() + 20, w * .70, sr.height() - 24), d.get("h_ram", []), CYAN, 0, 100)
        rr = min(21, sr.height() * .36)
        donut(p, sr.right() - rr - 2, sr.center().y() + 4, rr, d.get("ram_pct", 0), ORANGE,
              f"{d.get('ram_pct', 0):.0f}%")

    def storage(self, p, sr, d):
        w = sr.width()
        txt(p, R(sr.x(), sr.y(), w * .5, 14), "STORAGE", 7.5, TEXT, True)
        icon(p, "ssd", R(sr.x(), sr.y() + 19, 26, 32), DIM)
        bx, bw = sr.x() + 34, w * .50
        txt(p, R(bx, sr.y() + 14, 40, 11), "SSD", 5.8, DIM)
        p.setPen(Qt.NoPen)
        p.setBrush(alpha(CYAN, 40))
        p.drawRoundedRect(R(bx, sr.y() + 28, bw, 6), 3, 3)
        p.setBrush(CYAN)
        p.drawRoundedRect(R(bx, sr.y() + 28, bw * d.get("disk_pct", 0) / 100, 6), 3, 3)
        txt(p, R(bx, sr.y() + 38, bw * .62, 11),
            f"\u25CF R {d.get('read', 0):.1f} / W {d.get('write', 0):.1f} MB/s", 5.6, DIM)
        txt(p, R(bx + bw * .5, sr.y() + 38, bw * .5, 11),
            f"{d.get('disk_free', 0):.0f} GB FREE", 5.8, TEXT, True, Qt.AlignRight | Qt.AlignVCenter)
        rr = min(21, sr.height() * .36)
        cx, cy = sr.right() - rr - 2, sr.center().y() + 4
        donut(p, cx, cy, rr, d.get("disk_pct", 0), GREEN, "", 8)
        txt(p, R(cx - rr, cy - 9, 2 * rr, 12), f"{d.get('disk_free', 0):.0f}", 8, TEXT, True, Qt.AlignCenter)
        txt(p, R(cx - rr, cy + 2, 2 * rr, 9), "FREE", 5, DIM, False, Qt.AlignCenter)

    def thermal(self, p, sr, d):
        w = sr.width()
        txt(p, R(sr.x(), sr.y(), w, 14), "THERMAL STATUS", 7.5, TEXT, True)
        half = w / 2 - 6
        ct, gt = d.get("ctemp", 0), d.get("gtemp")
        ctext = ("~" if d.get("ctemp_est") else "") + f"{ct:.0f}\u00B0C"
        for i, (lab, val, hist, col) in enumerate([
            ("CPU", ctext, d.get("h_ctemp", []), CYAN),
            ("GPU", f"{gt:.0f}\u00B0C" if gt is not None else "N/A", d.get("h_gtemp", []), ORANGE),
        ]):
            x = sr.x() + i * (half + 12)
            txt(p, R(x, sr.y() + 14, 30, 13), lab, 6.2, DIM)
            txt(p, R(x, sr.y() + 12, half, 16), val, 9.5, col, True, Qt.AlignRight | Qt.AlignVCenter)
            spark(p, R(x, sr.y() + 29, half, max(10, sr.height() - 33)), hist, col, 20, 100)


# ============================================================
# WEATHER PANEL
# ============================================================

class WeatherPanel(Panel):

    def __init__(self):
        super().__init__("LOCAL WEATHER & ATMOSPHERE")
        self.data = {"temp": None}

    def paint_content(self, p, r):
        d = self.data
        w = r.width()
        desc = (d.get("description") or "loading").upper()
        kind = "sun" if "CLEAR" in desc or "SUN" in desc else "cloud"
        icon(p, kind, R(r.x(), r.y() + 2, 32, 32), ORANGE if kind == "sun" else CYAN)
        temp = f"{d['temp']:.0f}\u00B0C" if d.get("temp") is not None else "--\u00B0C"
        txt(p, R(r.x() + 40, r.y(), 70, 34), temp, 17, TEXT, True)
        txt(p, R(r.x() + 108, r.y() + 8, w * .5, 22), f"/ {desc[:16]}", 6.5, DIM)

        y2 = r.y() + r.height() * .56
        txt(p, R(r.x(), y2 - 2, w * .5, 11), "ATMOSPHERIC PRESSURE", 5.5, DIM)
        txt(p, R(r.x(), y2 + 9, w * .4, 16),
            f"{d['pressure']:.0f} hPa" if d.get("pressure") else "--", 9.5, TEXT, True)
        txt(p, R(r.x() + w * .40, y2 - 2, w * .3, 11), "WIND SPEED", 5.5, DIM)
        txt(p, R(r.x() + w * .40, y2 + 9, w * .3, 16),
            f"{d['wind']:.1f} km/h" if d.get("wind") is not None else "--", 9.5, TEXT, True)
        icon(p, "sat", R(r.right() - 62, r.y() + 2, 62, r.height() - 4), CYAN)


# ============================================================
# NETWORK PANEL
# ============================================================

class NetworkPanel(Panel):

    def __init__(self):
        super().__init__("NETWORK CONDITION")

    def paint_content(self, p, r):
        d = self.data
        w = r.width()
        cols = [
            ("PING", f"{d['ping']:.0f}ms" if d.get("ping") is not None else "--", 0.0),
            ("DOWNLOAD", f"{d.get('down', 0):.0f} Mbps", 0.27),
            ("UPLOAD", f"{d.get('up', 0):.0f} Mbps", 0.60),
        ]
        for lab, val, off in cols:
            txt(p, R(r.x() + w * off, r.y(), w * .3, 11), lab, 5.5, DIM)
            txt(p, R(r.x() + w * off, r.y() + 10, w * .32, 18), val, 10, TEXT, True)
        icon(p, "signal", R(r.right() - 26, r.y() + 2, 24, 22), GREEN if d.get("online", True) else RED)

        y2 = r.y() + r.height() * .55
        txt(p, R(r.x(), y2, w * .4, 11), "PACKET LOSS", 5.5, DIM)
        txt(p, R(r.x(), y2 + 10, w * .4, 18), f"{d.get('loss', 0):.1f}%", 10, TEXT, True)
        spark(p, R(r.x() + w * .38, y2 - 2, w * .62, r.bottom() - y2 + 2), d.get("h_ping", []), CYAN)


# ============================================================
# PROCESS PANEL
# ============================================================

class ProcessPanel(Panel):

    def __init__(self):
        super().__init__("ACTIVE WINDOWS & PROCESSES")

    def paint_content(self, p, r):
        procs = self.data.get("procs", [])
        gap = 7
        ch = (r.height() - gap * 4) / 5
        for i in range(5):
            card = R(r.x(), r.y() + i * (ch + gap), r.width(), ch)
            item = procs[i] if i < len(procs) else None
            active = bool(item and item["active"])

            p.setPen(QPen(alpha(CYAN, 230 if active else 70), 1.6 if active else 1))
            g = QLinearGradient(card.topLeft(), card.bottomLeft())
            g.setColorAt(0, QColor(20, 80, 110, 150 if active else 90))
            g.setColorAt(1, QColor(8, 36, 56, 130 if active else 90))
            p.setBrush(g)
            p.drawRoundedRect(card, 5, 5)
            if not item:
                continue

            isz = min(ch * .62, 40)
            ibox = R(card.x() + 9, card.center().y() - isz / 2, isz, isz)
            p.setBrush(alpha(CYAN, 25))
            p.setPen(QPen(alpha(CYAN, 120), 1))
            p.drawRoundedRect(ibox, 4, 4)
            icon(p, item["kind"], ibox.adjusted(5, 5, -5, -5), CYAN)

            tx = ibox.right() + 10
            tw = card.right() - tx - 14
            name = item["name"][:26]
            txt(p, R(tx, card.y() + ch * .08, tw, ch * .30), name, 7.8, TEXT, True)
            if active:
                nw = len(name) * 6.4 + 6
                txt(p, R(tx + nw, card.y() + ch * .08, 60, ch * .30), "[ACTIVE]", 6.5, CYAN, True)
            txt(p, R(tx, card.y() + ch * .38, tw, ch * .26), item["sub"], 6, DIM)

            by = card.y() + ch * .66
            icon(p, "chip", R(tx, by + 1, 10, 10), DIM)
            txt(p, R(tx + 13, by, 70, 12), item["ram"], 6.3, TEXT)
            scol = CYAN if item["status"] == "ACTIVE" else (GREEN if item["status"] == "RUNNING" else DIM)
            txt(p, R(card.right() - 90, by, 80, 12), "\u25CF " + item["status"], 6.2, scol, True,
                Qt.AlignRight | Qt.AlignVCenter)

            p.setBrush(DIM)
            p.setPen(Qt.NoPen)
            for k in range(3):
                p.drawEllipse(QPointF(card.right() - 9, card.y() + 9 + k * 4.5), 1.1, 1.1)


# ============================================================
# MEDIA PLAYER CONTROLS PANEL
# ============================================================

class MediaPanel(Panel):
    """Video / music player controls (system media keys)."""

    action = pyqtSignal(str)

    def __init__(self):
        super().__init__("MEDIA PLAYER CONTROLS")
        self.setFixedHeight(92)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 38, 12, 10)
        lay.setSpacing(6)

        buttons = [
            ("\u23EE", "Previous", "previous"),
            ("\u23EF", "Play / Pause", "play_pause"),
            ("\u23ED", "Next", "next"),
            ("\u23F9", "Stop", "stop"),
            ("MUTE", "Mute / Unmute", "mute"),
            ("VOL \u2212", "Volume down", "vol_down"),
            ("VOL +", "Volume up", "vol_up"),
        ]
        for text, tip, key in buttons:
            b = hud_button(text, tip)
            b.clicked.connect(lambda _=False, k=key: self.action.emit(k))
            lay.addWidget(b, 1)


# ============================================================
# CLI PANEL
# ============================================================

class CLIPanel(Panel):

    submitted = pyqtSignal(str)
    shortcut_requested = pyqtSignal()

    def __init__(self):
        super().__init__("COMMAND LINE INTERFACE // CLI")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 38, 12, 10)
        lay.setSpacing(4)

        top = QHBoxLayout()
        top.setSpacing(6)
        self.banner = QLabel("  J.A.R.V.I.S. CLI // TERMINAL v42")
        self.banner.setFont(make_font(7, True, True))
        self.banner.setStyleSheet(
            "color:#9fd8f0; background:rgba(2,10,18,200); padding:4px; border-radius:2px;")
        top.addWidget(self.banner, 1)
        self.btn_shortcut = hud_button("CREATE SHORTCUT", "Create the JARVIS desktop shortcut")
        self.btn_shortcut.clicked.connect(self.shortcut_requested.emit)
        top.addWidget(self.btn_shortcut)
        lay.addLayout(top)

        self.out = QTextEdit()
        self.out.setReadOnly(True)
        self.out.setFont(make_font(7.5, False, True))
        self.out.setFrameShape(QTextEdit.NoFrame)
        lay.addWidget(self.out, 1)

        row = QHBoxLayout()
        row.setSpacing(4)
        prompt = QLabel("jarvis@core:~ $")
        prompt.setFont(make_font(8, True, True))
        prompt.setStyleSheet(f"color:{GREEN.name()}; background:transparent;")
        row.addWidget(prompt)
        self.inp = QLineEdit()
        self.inp.setFont(make_font(8, False, True))
        self.inp.setPlaceholderText("talk to JARVIS or type /help")
        self.inp.returnPressed.connect(self._send)
        row.addWidget(self.inp, 1)
        self.btn_send = hud_button("SEND \u27A4", "Send command (Enter)")
        self.btn_send.clicked.connect(self._send)
        row.addWidget(self.btn_send)
        lay.addLayout(row)

    def _send(self):
        text = self.inp.text().strip()
        if text:
            self.inp.clear()
            self.submitted.emit(text)
        self.inp.setFocus()


# ============================================================
# HEADER BAR
# ============================================================

class HeaderBar(QWidget):

    def __init__(self):
        super().__init__()
        self.setFixedHeight(54)
        self.status = "OPTIMAL"
        self.online = True
        self.t0 = time.time()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        box = R(1, 3, w - 2, h - 6)

        g = QLinearGradient(box.topLeft(), box.bottomLeft())
        g.setColorAt(0, QColor(14, 46, 70, 200))
        g.setColorAt(1, QColor(7, 24, 40, 220))
        p.setBrush(g)
        p.setPen(QPen(alpha(CYAN, 110), 1.2))
        p.drawRoundedRect(box, 6, 6)

        clock_w, up_w, st_w, dt_w = 135, 200, 150, 125
        clock_x = w - 10 - clock_w
        up_x = clock_x - 14 - up_w
        st_x = up_x - 14 - st_w
        dt_x = st_x - 14 - dt_w

        txt(p, R(18, 3, dt_x - 30, h - 6),
            "J.A.R.V.I.S. v42  //  ADVANCED AI DESKTOP ASSISTANT",
            11.5, TEXT, True, spacing=1.6)

        p.setPen(QPen(alpha(CYAN, 60), 1))
        for x in (dt_x - 8, st_x - 8, up_x - 8, clock_x - 8):
            p.drawLine(QPointF(x, 12), QPointF(x, h - 12))

        now = datetime.datetime.now()
        txt(p, R(dt_x, 8, dt_w, 18), f"DATE: {now:%Y-%m-%d}", 6.5, DIM, False, mono=True)
        txt(p, R(dt_x, 26, dt_w, 18), f"NODE: {socket.gethostname()[:14].upper()}", 6.5, DIM, False, mono=True)

        ok = self.status == "OPTIMAL"
        col = GREEN if ok else ORANGE
        icon(p, "check", R(st_x, 14, 24, 24), col)
        txt(p, R(st_x + 32, 9, st_w - 32, 16), "SYSTEM STATUS", 6.2, DIM, True)
        txt(p, R(st_x + 32, 25, st_w - 32, 16), "\u25CF " + self.status, 7.5, col, True)

        ucol = CYAN if self.online else RED
        icon(p, "globe", R(up_x, 14, 24, 24), ucol)
        txt(p, R(up_x + 32, 9, up_w - 32, 16), "GLOBAL NETWORK UPLINK", 6.2, DIM, True)
        txt(p, R(up_x + 32, 25, up_w - 32, 16),
            "SECURE // ONLINE" if self.online else "LINK DOWN // OFFLINE", 6.8, ucol, True)

        elapsed = int(time.time() - self.t0)
        clock = f"{elapsed // 3600:02d}:{(elapsed // 60) % 60:02d}:{elapsed % 60:02d}"
        cb = R(clock_x, 8, clock_w, h - 16)
        p.setBrush(alpha(CYAN, 22))
        p.setPen(QPen(alpha(CYAN, 150), 1.2))
        p.drawRoundedRect(cb, 5, 5)
        txt(p, cb, clock, 15, CYAN, True, Qt.AlignCenter, mono=True, spacing=1.5)


# ============================================================
# CENTRAL JARVIS CORE
# ============================================================

STATE_COLOR = {"IDLE": CYAN, "LISTENING": CYAN, "THINKING": ORANGE, "SPEAKING": QColor(40, 175, 255)}


class CoreHUD(QWidget):

    microphone_toggled = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.state = "IDLE"
        self.mic = False
        self.ai_online = False
        self.angle = 0.0
        self.levels = [0.1] * 120
        self.hexlines = ["0x" + "".join(random.choice("0123456789ABCDEF") for _ in range(10)) for _ in range(5)]
        self.mic_area = QRectF()
        self.frame = 0
        self.setMinimumSize(430, 460)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(30)

    def animate(self):
        self.angle = (self.angle + 1.2) % 3600
        self.frame += 1
        target = {"IDLE": 0.06, "LISTENING": 0.40, "THINKING": 0.22, "SPEAKING": 0.95}.get(self.state, 0.1)
        new = self.levels[-1] * 0.45 + target * random.uniform(0.15, 1.0) * 0.55
        self.levels.append(new)
        self.levels = self.levels[-120:]
        if self.frame % 12 == 0:
            self.hexlines.pop(0)
            self.hexlines.append("0x" + "".join(random.choice("0123456789ABCDEF") for _ in range(10)))
        self.update()

    def mousePressEvent(self, event):
        if self.mic_area.contains(QPointF(event.pos())):
            self.microphone_toggled.emit(not self.mic)

    # ---------------------------------------------------------

    def pill(self, p, ccx, ccy, rr, side, label, kind, color, active):
        pw, ph = rr * 4.4, rr * 1.45
        if side > 0:
            rect = R(ccx, ccy - ph / 2, pw, ph)
            trect = R(ccx + rr, ccy - ph / 2, pw - rr, ph)
        else:
            rect = R(ccx - pw, ccy - ph / 2, pw, ph)
            trect = R(ccx - pw, ccy - ph / 2, pw - rr, ph)

        if active:
            p.setPen(Qt.NoPen)
            p.setBrush(alpha(color, 35))
            p.drawRoundedRect(rect.adjusted(-4, -4, 4, 4), ph / 2 + 4, ph / 2 + 4)
        p.setBrush(alpha(color, 85 if active else 40))
        p.setPen(QPen(alpha(color, 230 if active else 150), 1.6))
        p.drawRoundedRect(rect, ph / 2, ph / 2)

        txt(p, trect, label, max(6.5, rr * .30), TEXT if active else alpha(TEXT, 200), True,
            Qt.AlignCenter, spacing=1.2)

        p.setBrush(QColor(5, 22, 38))
        p.setPen(QPen(color, 2))
        p.drawEllipse(QPointF(ccx, ccy), rr, rr)
        icon(p, kind, R(ccx - rr * .62, ccy - rr * .62, rr * 1.24, rr * 1.24), color)

    def connector(self, p, cx, cy, R_, sx, sy, title, sub, tcolor):
        px, py = cx + sx * R_ * .655, cy + sy * R_ * .655
        ex, ey = cx + sx * R_ * .80, cy + sy * R_ * .93
        lx = cx + sx * R_ * 1.16
        p.setPen(QPen(alpha(CYAN, 150), 1))
        p.drawLine(QPointF(px, py), QPointF(ex, ey))
        p.drawLine(QPointF(ex, ey), QPointF(lx, ey))
        p.setBrush(CYAN)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(px, py), 3, 3)
        p.drawEllipse(QPointF(ex, ey), 2, 2)
        left = min(ex, lx)
        txt(p, R(left, ey - 18, 140, 14), title, 7.2, tcolor, True)
        txt(p, R(left, ey + 2, 140, 12), sub, 5.8, DIM)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h * 0.455
        Rr = min(w * 0.35, h * 0.355)
        c = QPointF(cx, cy)
        col = STATE_COLOR.get(self.state, CYAN)

        # background glow
        g = QRadialGradient(c, Rr * 1.3)
        g.setColorAt(0, alpha(CYAN, 55))
        g.setColorAt(.55, alpha(BLUE, 22))
        g.setColorAt(1, alpha(CYAN, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(c, Rr * 1.3, Rr * 1.3)

        # outer rings + degree numbers
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(alpha(CYAN, 80), 1))
        p.drawEllipse(c, Rr, Rr)
        p.setPen(QPen(alpha(CYAN, 45), 1))
        p.drawEllipse(c, Rr * .955, Rr * .955)
        for k in range(12):
            a = math.radians(k * 30 + self.angle * .15 - 90)
            tx, ty = cx + math.cos(a) * Rr * .90, cy + math.sin(a) * Rr * .90
            txt(p, R(tx - 15, ty - 6, 30, 12), str(k * 30), 5.5, alpha(DIM, 210), False, Qt.AlignCenter)

        # dashed rotating ring
        pen = QPen(alpha(CYAN, 130), 2)
        pen.setStyle(Qt.CustomDashLine)
        pen.setDashPattern([1.5, 5.0])
        pen.setDashOffset(self.angle * .25)
        p.setPen(pen)
        p.drawEllipse(c, Rr * .83, Rr * .83)

        # tick ring (counter rotation) + orange markers
        for i in range(120):
            a = math.radians(i * 3 - self.angle * .6)
            r1 = Rr * (.745 if i % 5 == 0 else .765)
            p.setPen(QPen(alpha(CYAN, 170 if i % 5 == 0 else 100), 1.3))
            p.drawLine(QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                       QPointF(cx + math.cos(a) * Rr * .79, cy + math.sin(a) * Rr * .79))
        p.setPen(QPen(ORANGE, 3))
        for k in range(4):
            a = math.radians(45 + 90 * k - self.angle * .6)
            p.drawLine(QPointF(cx + math.cos(a) * Rr * .72, cy + math.sin(a) * Rr * .72),
                       QPointF(cx + math.cos(a) * Rr * .79, cy + math.sin(a) * Rr * .79))

        # thick arcs
        pen = QPen(alpha(col, 235), 7)
        pen.setCapStyle(Qt.FlatCap)
        p.setPen(pen)
        p.drawArc(QRectF(cx - Rr * .68, cy - Rr * .68, Rr * 1.36, Rr * 1.36),
                  int(-self.angle * 2 * 16), 230 * 16)
        p.setPen(QPen(alpha(BLUE, 210), 4))
        p.drawArc(QRectF(cx - Rr * .62, cy - Rr * .62, Rr * 1.24, Rr * 1.24),
                  int((self.angle * 1.5 + 90) * 16), 110 * 16)
        p.setPen(QPen(alpha(CYAN, 110), 1))
        p.drawEllipse(c, Rr * .60, Rr * .60)

        # circular waveform
        lv = self.levels[-96:]
        for i, v in enumerate(lv):
            a = math.radians(i * 360 / len(lv) - 90)
            r1, r2 = Rr * .515, Rr * .515 + 3 + v * Rr * .085
            p.setPen(QPen(alpha(col, 215), 1.8))
            p.drawLine(QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                       QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2))

        # inner disc
        p.setBrush(QColor(4, 18, 32, 240))
        p.setPen(QPen(alpha(CYAN, 230), 2))
        p.drawEllipse(c, Rr * .47, Rr * .47)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(alpha(CYAN, 70), 1))
        p.drawEllipse(c, Rr * .43, Rr * .43)
        p.setPen(QPen(alpha(CYAN, 120), 2))
        p.drawArc(QRectF(cx - Rr * .36, cy - Rr * .36, Rr * .72, Rr * .72), 215 * 16, 110 * 16)

        # title
        f = make_font(10, True, spacing=Rr * .02)
        f.setPixelSize(max(14, int(Rr * .125)))
        p.setFont(f)
        p.setPen(QColor(150, 235, 255))
        p.drawText(R(cx - Rr * .46, cy - Rr * .16, Rr * .92, Rr * .2), int(Qt.AlignCenter), "J.A.R.V.I.S.")
        f2 = make_font(6, False, spacing=.8)
        f2.setPixelSize(max(8, int(Rr * .042)))
        p.setFont(f2)
        p.setPen(DIM)
        p.drawText(R(cx - Rr * .46, cy + Rr * .06, Rr * .92, Rr * .1), int(Qt.AlignCenter),
                   "SYSTEM ONLINE // AI ASSISTANT")

        # state pills
        rr = Rr * .118
        self.pill(p, cx - Rr * .64, cy + Rr * .04, rr, -1, "LISTENING", "mic", CYAN, self.state == "LISTENING")
        self.pill(p, cx + Rr * .47, cy - Rr * .36, rr, 1, "THINKING", "brain", ORANGE, self.state == "THINKING")
        self.pill(p, cx + Rr * .56, cy + Rr * .34, rr, 1, "SPEAKING", "wave", QColor(40, 175, 255),
                  self.state == "SPEAKING")

        # connectors
        self.connector(p, cx, cy, Rr, -1, -1, "DISPLAY", "RENDER 60 FPS", TEXT)
        self.connector(p, cx, cy, Rr, 1, -1, "RUNNING" if self.ai_online else "OFFLINE",
                       "NEURAL CORE", GREEN if self.ai_online else RED)
        self.connector(p, cx, cy, Rr, -1, 1, "GROUND", "LOCAL NODE", TEXT)
        self.connector(p, cx, cy, Rr, 1, 1, "RUNNING" if self.mic else "STANDBY",
                       "VOICE ENGINE", GREEN if self.mic else ORANGE)

        # mic status box
        bw, bh = Rr * .78, Rr * .27
        box = R(cx - bw / 2, cy + Rr * .76, bw, bh)
        self.mic_area = box
        mc = GREEN if self.mic else RED
        g = QLinearGradient(box.topLeft(), box.bottomLeft())
        g.setColorAt(0, QColor(18, 60, 88, 230))
        g.setColorAt(1, QColor(8, 30, 48, 230))
        p.setBrush(g)
        p.setPen(QPen(alpha(CYAN, 170), 1.3))
        p.drawRoundedRect(box, 6, 6)
        txt(p, R(box.x(), box.y() + 3, box.width(), bh * .38), "MIC STATUS", 6.2, TEXT, True,
            Qt.AlignCenter, spacing=1)
        row = R(box.x(), box.y() + bh * .42, box.width(), bh * .55)
        txt(p, R(row.x() + 8, row.y(), row.width() * .30, row.height()), "MIC ON", 6.8,
            GREEN if self.mic else alpha(GREEN, 110), True, Qt.AlignLeft | Qt.AlignVCenter)
        txt(p, R(row.right() - row.width() * .30 - 8, row.y(), row.width() * .30, row.height()), "MIC OFF", 6.8,
            RED if not self.mic else alpha(RED, 110), True, Qt.AlignRight | Qt.AlignVCenter)
        tw, th = row.width() * .34, row.height() * .72
        track = R(row.center().x() - tw / 2, row.center().y() - th / 2, tw, th)
        p.setBrush(alpha(mc, 60))
        p.setPen(QPen(mc, 1.4))
        p.drawRoundedRect(track, th / 2, th / 2)
        kx = track.left() + th / 2 if self.mic else track.right() - th / 2
        p.setBrush(QColor(8, 30, 48))
        p.setPen(QPen(mc, 1.8))
        p.drawEllipse(QPointF(kx, track.center().y()), th * .46, th * .46)
        icon(p, "mic", R(kx - th * .3, track.center().y() - th * .32, th * .6, th * .64), mc)

        # bottom waveform
        wy = cy + Rr * 1.21
        wl = self.levels[-80:]
        x0, x1 = cx - Rr * 1.05, cx - Rr * .08
        for i, v in enumerate(wl):
            x = x0 + (x1 - x0) * i / len(wl)
            env = math.sin(math.pi * i / len(wl)) ** .7
            amp = 3 + v * 20 * env
            p.setPen(QPen(alpha(CYAN, 200), 1.4))
            p.drawLine(QPointF(x, wy - amp), QPointF(x, wy + amp))

        # bottom right data readout
        for i, line in enumerate(self.hexlines):
            txt(p, R(cx + Rr * .10, wy - 21 + i * 9, 100, 9), line, 5, alpha(DIM, 190), False, mono=True)
        p.setPen(QPen(alpha(CYAN, 150), 1.6))
        for i in range(34):
            x = cx + Rr * .72 + i * 4.2
            y = wy + math.sin(i * .7 + self.angle * .08) * (3 + self.levels[-(i % 20) - 1] * 7)
            p.drawPoint(QPointF(x, y))


# ============================================================
# MAIN WINDOW
# ============================================================

class Jarvis(QWidget):

    def __init__(self):
        super().__init__()
        self.setWindowTitle("J.A.R.V.I.S. v42 // AI DESKTOP ASSISTANT")
        self.resize(1450, 900)
        self.setMinimumSize(1180, 760)

        self.bus = EventBus()
        self.bus.log.connect(self.add_log)
        self.bus.state.connect(self.update_state)
        self.bus.weather.connect(self.weather_panel_update)
        self.bus.telemetry.connect(self.on_telemetry)
        self.bus.microphone_error.connect(lambda m: self.add_log("[ERR] " + m))
        self.bus.confirm.connect(self.ask_confirm)
        self.bus.confirm_requested.connect(self.ask_confirm)
        self.bus.log_requested.connect(self.add_log)
        self.bus.quit_requested.connect(self.shutdown_app)

        if jarvis_tools:
            jarvis_tools.setup(self.bus)

        self.last = {}
        self.build_interface()

        self.ai = Assistant(self.bus, self.system_context)
        self.core.microphone_toggled.connect(self.toggle_microphone)
        self.cli.submitted.connect(self.submit_command)
        self.cli.shortcut_requested.connect(self.create_shortcut_ui)
        self.media.action.connect(self.media_action)
        self.ai.start()

        self.worker = TelemetryWorker(self.bus)
        self.worker.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)

        for line in ("Initialising Jarvis Neural Network... OK",
                     "Audio input stream active. State: IDLE",
                     "Telemetry worker online.",
                     "Network handshake completed with primary node."):
            self.add_log("[INFO] " + line)

        threading.Thread(target=self.weather_worker, daemon=True).start()

    def build_interface(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 20, 26, 22)
        root.setSpacing(14)

        self.header = HeaderBar()
        root.addWidget(self.header)

        cols = QHBoxLayout()
        cols.setSpacing(16)
        root.addLayout(cols, 1)

        left = QVBoxLayout()
        left.setSpacing(14)
        self.telemetry = TelemetryPanel()
        self.weather = WeatherPanel()
        self.network = NetworkPanel()
        left.addWidget(self.telemetry, 31)
        left.addWidget(self.weather, 10)
        left.addWidget(self.network, 11)
        cols.addLayout(left, 28)

        self.core = CoreHUD()
        cols.addWidget(self.core, 46)

        right = QVBoxLayout()
        right.setSpacing(14)
        self.procs = ProcessPanel()
        self.media = MediaPanel()
        self.cli = CLIPanel()
        self.out = self.cli.out
        right.addWidget(self.procs, 36)
        right.addWidget(self.media)              # fixed height
        right.addWidget(self.cli, 18)
        cols.addLayout(right, 28)

        self.setStyleSheet(f"""
            QTextEdit {{
                background: rgba(2,10,18,150); color: #bfe9ff;
                border: none; padding: 4px;
            }}
            QLineEdit {{
                background: rgba(2,10,18,150); color: {CYAN.name()};
                border: 1px solid {BORDER.name()}; border-radius: 3px; padding: 3px;
            }}
            QScrollBar:vertical {{ background: transparent; width: 6px; }}
            QScrollBar::handle:vertical {{ background: {BORDER.name()}; border-radius: 3px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

    # ---------- window background ----------

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()

        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor(8, 22, 36))
        g.setColorAt(.5, QColor(5, 15, 27))
        g.setColorAt(1, QColor(3, 9, 17))
        p.fillRect(self.rect(), g)

        rg = QRadialGradient(QPointF(w / 2, h * .48), max(w, h) * .55)
        rg.setColorAt(0, QColor(20, 90, 130, 70))
        rg.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(self.rect(), rg)

        p.setPen(QPen(QColor(30, 130, 180, 14), 1))
        for x in range(0, w, 40):
            p.drawLine(x, 0, x, h)
        for y in range(0, h, 40):
            p.drawLine(0, y, w, y)

        frame = R(10, 10, w - 20, h - 20)
        p.setBrush(QColor(12, 38, 58, 70))
        p.setPen(QPen(alpha(CYAN, 70), 1.4))
        p.drawRoundedRect(frame, 12, 12)

        top = self.header.geometry().bottom() + 6
        left, right, bottom = 20, w - 20, h - 12
        p.setPen(QPen(alpha(CYAN, 200), 2))
        L = 22
        for (x, y, sx, sy) in ((left, top, 1, 1), (right, top, -1, 1),
                               (left, bottom, 1, -1), (right, bottom, -1, -1)):
            p.drawLine(x, y, x + sx * L, y)
            p.drawLine(x, y, x, y + sy * L)

    # ---------- data ----------

    def on_telemetry(self, d):
        self.last = d
        self.telemetry.set_data(d)
        self.network.set_data(d)
        self.procs.set_data(d)
        self.header.online = d.get("online", True)
        self.header.status = "OPTIMAL" if d["cpu"] < 85 and d["ram_pct"] < 90 else "HIGH LOAD"

    def tick(self):
        self.header.update()
        self.core.ai_online = self.ai.ai_online

    def system_context(self):
        d = self.last
        if not d:
            return f"Time: {datetime.datetime.now()}"
        return (f"Time: {datetime.datetime.now()}\n"
                f"CPU: {d['cpu']:.0f}% at {d['ghz']:.1f} GHz\n"
                f"RAM: {d['ram_pct']:.0f}% ({d['ram_used']:.1f}/{d['ram_total']:.0f} GB)\n"
                f"Storage used: {d['disk_pct']:.0f}%, free {d['disk_free']:.0f} GB\n"
                f"Ping: {d['ping']} ms, down {d['down']:.0f} Mbps, up {d['up']:.0f} Mbps\n")

    def weather_panel_update(self, data):
        self.weather.set_data(data)

    def weather_worker(self):
        while True:
            try:
                if WEATHER_API_KEY:
                    data = requests.get(
                        "https://api.openweathermap.org/data/2.5/weather",
                        params={"q": WEATHER_CITY, "appid": WEATHER_API_KEY, "units": "metric"},
                        timeout=10).json()
                    result = {"temp": data["main"]["temp"], "pressure": data["main"]["pressure"],
                              "description": data["weather"][0]["description"],
                              "wind": data["wind"]["speed"] * 3.6}
                else:
                    cur = requests.get(f"https://wttr.in/{WEATHER_CITY}", params={"format": "j1"},
                                       timeout=10).json()["current_condition"][0]
                    result = {"temp": float(cur["temp_C"]), "pressure": float(cur["pressure"]),
                              "description": cur["weatherDesc"][0]["value"],
                              "wind": float(cur["windspeedKmph"])}
                self.bus.weather.emit(result)
            except Exception as error:
                self.bus.log.emit(f"[WARN] Weather unavailable: {error}")
            time.sleep(600)

    # ---------- CLI ----------

    def submit_command(self, command):
        cmd = command.lower().strip()
        if cmd in ("/help", "help"):
            self.add_log("[INFO] Commands: /help /stats /mic /tools /shortcut /clear /time")
        elif cmd == "/stats":
            self.add_log("[INFO] " + self.system_context().replace("\n", " | "))
        elif cmd == "/mic":
            self.toggle_microphone(not self.core.mic)
        elif cmd == "/tools":
            names = [t.__name__ for t in jarvis_tools.TOOLS] if jarvis_tools else []
            self.add_log("[INFO] Tools: " + (", ".join(names) or "none loaded"))
        elif cmd == "/shortcut":
            self.create_shortcut_ui()
        elif cmd == "/clear":
            self.cli.out.clear()
        elif cmd == "/time":
            self.add_log("[INFO] " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        else:
            self.ai.submit(command)

    def create_shortcut_ui(self):
        try:
            self.add_log(f"[INFO] Desktop shortcut created: {create_desktop_shortcut()}")
        except Exception as error:
            self.add_log(f"[ERR] Shortcut: {error}")

    def media_action(self, key):
        if not jarvis_tools:
            self.add_log("[ERR] jarvis_tools not loaded, media controls unavailable.")
            return
        actions = {
            "previous":   lambda: jarvis_tools.media_control("previous"),
            "play_pause": lambda: jarvis_tools.media_control("play_pause"),
            "next":       lambda: jarvis_tools.media_control("next"),
            "stop":       lambda: jarvis_tools.media_control("stop"),
            "mute":       lambda: jarvis_tools.toggle_mute(),
            "vol_down":   lambda: jarvis_tools.change_volume("down", 5),
            "vol_up":     lambda: jarvis_tools.change_volume("up", 5),
        }

        def run():
            result = actions[key]()
            if str(result).startswith("Error"):
                self.bus.log.emit("[ERR] " + str(result))

        threading.Thread(target=run, daemon=True).start()

    def toggle_microphone(self, enabled):
        self.core.mic = enabled
        self.ai.mic_enabled = enabled
        self.core.state = "LISTENING" if enabled else "IDLE"
        self.add_log("[INFO] Microphone " + ("ENABLED." if enabled else "DISABLED."))

    def update_state(self, state):
        self.core.state = state

    def ask_confirm(self, text):
        answer = QMessageBox.question(
            self, "JARVIS // CONFIRMATION", text,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if jarvis_tools:
            jarvis_tools.deliver_answer(answer == QMessageBox.Yes)

    def add_log(self, message):
        colors = {"[INFO]": "#3ee6ff", "[WARN]": "#ffbd55", "[ERR]": "#ff6060",
                  "[USER]": "#ffffff", "[JARVIS]": "#7dffb0"}
        color = next((v for k, v in colors.items() if message.startswith(k)), "#9ad")
        self.cli.out.append(f'<span style="color:{color}">{html.escape(message)}</span>')

    def shutdown_app(self):
        """Close the window gracefully; the app exits when the last window closes."""
        self.close()
        QTimer.singleShot(1500, QApplication.quit)   # safety net

    def closeEvent(self, event):
        self.ai.stop()
        self.worker.stop()
        event.accept()

    # ============================================================
    # F11 FULLSCREEN CONTROL
    # ============================================================

    def toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.add_log("[INFO] Fullscreen disabled.")
        else:
            self.showFullScreen()
            self.add_log("[INFO] Fullscreen enabled.")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_F11:
            self.toggle_fullscreen()
            event.accept()
            return

        if event.key() == Qt.Key_Escape and self.isFullScreen():
            self.showNormal()
            self.add_log("[INFO] Fullscreen disabled.")
            event.accept()
            return

        super().keyPressEvent(event)
        
# ============================================================
# EMBLEM ICON + WINDOWS DESKTOP SHORTCUT
# ============================================================

def find_emblem():
    """Locate the emblem image inside the assets folder."""
    for name in EMBLEM_NAMES:
        candidate = ASSET_DIR / name
        if candidate.exists():
            return candidate
    if ASSET_DIR.exists():                         # fallback: any image in assets/
        for candidate in sorted(ASSET_DIR.iterdir()):
            if candidate.suffix.lower() in EMBLEM_EXTENSIONS:
                return candidate
    return None


def create_icon():
    """Convert the emblem in assets/ to a square multi-size .ico and return its path."""
    source = find_emblem()
    if source is None:
        print(f"Icon error: no emblem image found in {ASSET_DIR}")
        return None

    if source.suffix.lower() == ".ico":
        return source

    target = source.with_suffix(".ico")
    try:
        if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
            return target                          # already up to date

        from PIL import Image
        image = Image.open(source).convert("RGBA")
        side = max(image.size)                     # pad to a square so it is not stretched
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
        square.save(target, format="ICO",
                    sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
        return target
    except Exception as error:
        print("Icon error:", error)
        return None


def create_desktop_shortcut():
    """Create a reliable JARVIS shortcut on the actual Windows Desktop."""

    if os.name != "nt":
        raise OSError("Desktop shortcut creation is supported on Windows only.")

    import base64
    import ctypes
    from ctypes import wintypes

    script = Path(__file__).resolve()
    desktop = None

    # Find the real Desktop folder, including redirected/OneDrive Desktop.
    try:
        buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
        result = ctypes.windll.shell32.SHGetFolderPathW(
            None, 0x0010, None, 0, buf
        )
        if result == 0 and buf.value:
            desktop = Path(buf.value)
    except Exception:
        pass

    if desktop is None:
        desktop = Path.home() / "Desktop"

    desktop.mkdir(parents=True, exist_ok=True)
    shortcut = desktop / "JARVIS.lnk"

    # Support both Python script and frozen executable.
    if getattr(sys, "frozen", False):
        target = Path(sys.executable).resolve()
        arguments = ""
        working_dir = target.parent
    else:
        target = Path(sys.executable).resolve()

        # Prefer pythonw.exe to avoid opening a console window.
        pythonw = target.with_name("pythonw.exe")
        if pythonw.exists():
            target = pythonw

        arguments = f'"{script}"'
        working_dir = script.parent

    # Icon is optional: shortcut creation must still succeed without it.
    icon_path = create_icon()
    icon_value = str(icon_path.resolve()) if icon_path else str(target)

    def b64(value):
        return base64.b64encode(
            str(value).encode("utf-8")
        ).decode("ascii")

    values = {
        "shortcut": b64(shortcut),
        "target": b64(target),
        "arguments": b64(arguments),
        "working": b64(working_dir),
        "icon": b64(icon_value),
    }

    ps_script = r"""
$ErrorActionPreference = 'Stop'

function Decode([string]$value) {
    $bytes = [Convert]::FromBase64String($value)
    return [Text.Encoding]::UTF8.GetString($bytes)
}

$shortcutPath = Decode '__SHORTCUT__'
$targetPath   = Decode '__TARGET__'
$arguments    = Decode '__ARGUMENTS__'
$workingDir   = Decode '__WORKING__'
$iconPath     = Decode '__ICON__'

$folder = Split-Path -Parent $shortcutPath
New-Item -ItemType Directory -Force -Path $folder | Out-Null

$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($shortcutPath)

$link.TargetPath = $targetPath
$link.Arguments = $arguments
$link.WorkingDirectory = $workingDir
$link.Description = 'J.A.R.V.I.S. AI Desktop Assistant'
$link.IconLocation = "$iconPath,0"
$link.WindowStyle = 1
$link.Save()

if (-not (Test-Path -LiteralPath $shortcutPath)) {
    throw 'Shortcut file was not created.'
}
"""

    for key, value in values.items():
        ps_script = ps_script.replace(
            f"__{key.upper()}__", value
        )

    encoded_script = base64.b64encode(
        ps_script.encode("utf-16le")
    ).decode("ascii")

    result = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-EncodedCommand", encoded_script
        ],
        capture_output=True,
        text=True,
        timeout=30
    )

    if result.returncode != 0:
        raise RuntimeError(
            "Shortcut creation failed: " +
            (result.stderr.strip() or result.stdout.strip())
        )

    if not shortcut.is_file():
        raise FileNotFoundError(
            f"Shortcut was not found after creation: {shortcut}"
        )

    return shortcut


# ============================================================
# ENTRY POINT
# ============================================================

def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    app = QApplication(sys.argv)

    icon_path = create_icon()
    if icon_path:
        app.setWindowIcon(QIcon(str(icon_path)))

    window = Jarvis()
    window.show()

    if os.name == "nt":
        try:
            shortcut = (
                Path.home() / "Desktop" / "JARVIS.lnk"
            )

            # Use the actual Desktop directory resolved by Windows.
            if not shortcut.exists():
                created = create_desktop_shortcut()
                window.add_log(
                    f"[INFO] Desktop shortcut created: {created}"
                )
            else:
                window.add_log("[INFO] Desktop shortcut already exists.")

        except Exception as error:
            window.add_log(f"[WARN] Shortcut creation: {error}")

    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
