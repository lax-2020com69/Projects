
"""
J.A.R.V.I.S. v42 — System Tools
File: jarvis_tools.py

Windows desktop assistant tools.

Required:
    pip install psutil requests pyautogui

Optional:
    pip install pycaw comtypes screen-brightness-control

Integration:
    from jarvis_tools import setup, TOOLS
    setup(bus)

The GUI bus should expose:
    confirm_requested = pyqtSignal(str)
    log_requested = pyqtSignal(str)

Call deliver_answer(True/False) when the user accepts/rejects
a confirmation dialog.
"""

import os
import re
import sys
import time
import shutil
import queue
import threading
import subprocess
import datetime
import webbrowser
import platform
import socket
import json
import xml.etree.ElementTree as ET

from pathlib import Path
from urllib.parse import quote, urlparse
from functools import wraps

import psutil
import requests


# ============================================================
# CONFIGURATION
# ============================================================

IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"
IS_LINUX = sys.platform.startswith("linux")

TOOLS = []
_bus = None

_answers = queue.Queue()
_confirm_lock = threading.Lock()

HEADERS = {
    "User-Agent": "JARVIS-Desktop-Assistant/42.0"
}

REQUEST_TIMEOUT = 12

APP_ALIASES = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "calc": ["calc.exe"],
    "paint": ["mspaint.exe"],
    "cmd": ["cmd.exe"],
    "command prompt": ["cmd.exe"],
    "powershell": ["powershell.exe"],
    "terminal": ["wt.exe", "powershell.exe"],
    "task manager": ["taskmgr.exe"],
    "explorer": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "chrome": ["chrome.exe"],
    "google chrome": ["chrome.exe"],
    "edge": ["msedge.exe"],
    "firefox": ["firefox.exe"],
    "vscode": ["code"],
    "visual studio code": ["code"],
    "spotify": ["spotify.exe"],
    "discord": ["discord.exe"],
}


# ============================================================
# BUS / GUI INTEGRATION
# ============================================================

def setup(bus):
    """Connect the tool system to the JARVIS GUI signal bus."""
    global _bus
    _bus = bus


def _log(message):
    """Send log messages to GUI, or print if GUI is unavailable."""
    message = str(message)

    try:
        if _bus is not None and hasattr(_bus, "log_requested"):
            _bus.log_requested.emit(message)
            return
    except Exception:
        pass

    print("[JARVIS]", message)


def deliver_answer(approved):
    """
    Called by the GUI after the user responds to a confirmation.

    Example:
        deliver_answer(True)
        deliver_answer(False)
    """
    try:
        _answers.put_nowait(bool(approved))
    except queue.Full:
        pass


def confirm(message, timeout=60):
    """
    Request confirmation through the GUI.

    IMPORTANT:
    Call confirmation-dependent tools from a worker thread,
    not from the GUI main thread.
    """
    if _bus is None:
        _log("Confirmation unavailable: GUI bus not connected.")
        return False

    if not hasattr(_bus, "confirm_requested"):
        _log("Confirmation signal is missing.")
        return False

    with _confirm_lock:
        while not _answers.empty():
            try:
                _answers.get_nowait()
            except queue.Empty:
                break

        try:
            _bus.confirm_requested.emit(str(message))
        except Exception as exc:
            _log(f"Confirmation error: {exc}")
            return False

        try:
            return _answers.get(timeout=timeout)
        except queue.Empty:
            _log("Confirmation timed out.")
            return False


# ============================================================
# TOOL REGISTRY
# ============================================================

def tool(name=None, description=""):
    """
    Register a function as a JARVIS tool.

    TOOLS contains callable Python functions with metadata.
    """
    def decorator(func):
        tool_name = name or func.__name__

        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                _log(f"{tool_name}: completed")
                return result
            except Exception as exc:
                _log(f"{tool_name}: {exc}")
                return f"Error: {exc}"

        wrapper.tool_name = tool_name
        wrapper.description = description or func.__doc__ or ""
        wrapper.original_function = func

        TOOLS.append(wrapper)
        return wrapper

    return decorator


# ============================================================
# GENERAL HELPERS
# ============================================================

def _get_json(url, params=None):
    response = requests.get(
        url,
        params=params,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def _get_text(url, params=None):
    response = requests.get(
        url,
        params=params,
        headers=HEADERS,
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()
    return response.text


def _safe_name(value):
    return re.sub(r"[^a-zA-Z0-9_. -]", "", str(value)).strip()


def _valid_url(url):
    parsed = urlparse(str(url))

    if parsed.scheme not in ("http", "https"):
        return False

    return bool(parsed.netloc)


def _launch(command):
    if IS_WIN:
        return subprocess.Popen(
            command,
            shell=False,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
        )

    return subprocess.Popen(command, shell=False)


def _keys(keys):
    try:
        import pyautogui
        pyautogui.hotkey(*keys)
        return True
    except Exception as exc:
        return str(exc)


# ============================================================
# APPLICATION CONTROL
# ============================================================

@tool(description="Open an installed application.")
def open_application(name: str):
    """Open an application by its registered name."""
    app = str(name).lower().strip()

    if app not in APP_ALIASES:
        return (
            f"Application '{name}' is not in the approved application list. "
            "Add its executable to APP_ALIASES first."
        )

    errors = []

    for executable in APP_ALIASES[app]:
        try:
            _launch([executable])
            return f"Opening {name}."
        except Exception as exc:
            errors.append(str(exc))

    return f"Could not open {name}: {'; '.join(errors)}"


@tool(description="Close an application after confirmation.")
def close_application(name: str):
    """Close an application by process name."""
    process_name = str(name).strip()

    if not re.fullmatch(r"[a-zA-Z0-9_. -]+", process_name):
        return "Invalid process name."

    if not confirm(f"Close application: {process_name}?"):
        return "Cancelled."

    matches = []

    for process in psutil.process_iter(["pid", "name"]):
        try:
            if process_name.lower() in (
                process.info["name"] or ""
            ).lower():
                matches.append(process)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if not matches:
        return f"No matching process found for {process_name}."

    closed = 0

    for process in matches:
        try:
            process.terminate()
            closed += 1
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    return f"Close request sent to {closed} process(es)."


# ============================================================
# WEB CONTROL
# ============================================================

@tool(description="Open a website in the default browser.")
def open_website(url: str):
    """Open a valid HTTP or HTTPS website."""
    url = str(url).strip()

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    if not _valid_url(url):
        return "Invalid website address."

    webbrowser.open(url)
    return f"Opening {url}."


@tool(description="Search the web.")
def web_search(query: str):
    """Search the web using the default browser."""
    query = str(query).strip()

    if not query:
        return "Search query is empty."

    url = "https://www.google.com/search?q=" + quote(query)
    webbrowser.open(url)

    return f"Searching the web for: {query}"


@tool(description="Search for a video on YouTube.")
def play_on_youtube(query: str):
    """Open YouTube search results."""
    query = str(query).strip()

    if not query:
        return "Video search query is empty."

    url = "https://www.youtube.com/results?search_query=" + quote(query)
    webbrowser.open(url)

    return f"Searching YouTube for {query}."


# ============================================================
# VOLUME CONTROL
# ============================================================

def _win_volume():
    from ctypes import cast, POINTER
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import (
        AudioUtilities,
        IAudioEndpointVolume
    )

    device = AudioUtilities.GetSpeakers()
    interface = device.Activate(
        IAudioEndpointVolume._iid_,
        CLSCTX_ALL,
        None
    )

    return cast(interface, POINTER(IAudioEndpointVolume))


@tool(description="Set Windows master volume from 0 to 100.")
def set_volume(level: int):
    """Set master volume."""
    if not IS_WIN:
        return "Windows volume control is not available."

    level = max(0, min(100, int(level)))

    try:
        volume = _win_volume()
        volume.SetMasterVolumeLevelScalar(level / 100, None)
        return f"Volume set to {level}%."
    except Exception as exc:
        return f"Volume error: {exc}. Install pycaw and comtypes."


@tool(description="Increase or decrease Windows volume.")
def change_volume(amount: int):
    """Change volume by a percentage."""
    if not IS_WIN:
        return "Windows volume control is not available."

    try:
        volume = _win_volume()
        current = volume.GetMasterVolumeLevelScalar()
        updated = max(0, min(1, current + int(amount) / 100))
        volume.SetMasterVolumeLevelScalar(updated, None)

        return f"Volume changed to {round(updated * 100)}%."
    except Exception as exc:
        return f"Volume error: {exc}"


@tool(description="Toggle Windows mute.")
def toggle_mute():
    """Toggle master audio mute."""
    if not IS_WIN:
        return "Mute control is only configured for Windows."

    try:
        volume = _win_volume()
        muted = bool(volume.GetMute())
        volume.SetMute(not muted, None)

        return "Audio muted." if not muted else "Audio unmuted."
    except Exception as exc:
        return f"Mute error: {exc}"


@tool(description="Control media playback.")
def media_control(action: str):
    """Play, pause, next, or previous media."""
    actions = {
        "play": "playpause",
        "pause": "playpause",
        "play_pause": "playpause",
        "next": "nexttrack",
        "previous": "prevtrack",
        "prev": "prevtrack",
        "stop": "stop"
    }

    action = str(action).lower().strip()

    if action not in actions:
        return "Supported actions: play, pause, next, previous, stop."

    try:
        import pyautogui
        pyautogui.press(actions[action])
        return f"Media command sent: {action}."
    except Exception as exc:
        return f"Media error: {exc}"


# ============================================================
# DISPLAY CONTROL
# ============================================================

@tool(description="Set screen brightness from 0 to 100.")
def set_brightness(level: int):
    """Set display brightness."""
    level = max(0, min(100, int(level)))

    try:
        import screen_brightness_control as sbc
        sbc.set_brightness(level)
        return f"Brightness set to {level}%."
    except ImportError:
        return "Install screen-brightness-control to use this feature."
    except Exception as exc:
        return f"Brightness error: {exc}"


@tool(description="Take a screenshot.")
def take_screenshot():
    """Capture the desktop and save it in Pictures/JARVIS."""
    try:
        import pyautogui

        folder = Path.home() / "Pictures" / "JARVIS"
        folder.mkdir(parents=True, exist_ok=True)

        filename = datetime.datetime.now().strftime(
            "screenshot_%Y%m%d_%H%M%S.png"
        )

        path = folder / filename
        pyautogui.screenshot().save(path)

        return f"Screenshot saved: {path}"

    except Exception as exc:
        return f"Screenshot error: {exc}"


# ============================================================
# KEYBOARD AND CLIPBOARD
# ============================================================

@tool(description="Type text into the currently focused application.")
def type_text(text: str):
    """Type text using the keyboard."""
    try:
        import pyautogui
        pyautogui.write(str(text), interval=0.01)
        return "Text typed."
    except Exception as exc:
        return f"Typing error: {exc}"


@tool(description="Press a safe keyboard shortcut. Use 'f11' to maximize / go fullscreen, 'win+up' to maximize a window, 'win+down' to restore or minimize it.")
def press_keys(keys: str):
    """Press a limited set of approved keyboard shortcuts."""
    allowed = {
        "enter": ["enter"],
        "escape": ["esc"],
        "esc": ["esc"],
        "tab": ["tab"],
        "space": ["space"],
        "ctrl+c": ["ctrl", "c"],
        "ctrl+v": ["ctrl", "v"],
        "ctrl+x": ["ctrl", "x"],
        "ctrl+a": ["ctrl", "a"],
        "ctrl+s": ["ctrl", "s"],
        "ctrl+z": ["ctrl", "z"],
        "ctrl+shift+s": ["ctrl", "shift", "s"],
        "alt+tab": ["alt", "tab"],
        "win+d": ["win", "d"],
        "win+e": ["win", "e"],
        "f11": ["f11"],
        "f5": ["f5"],
        "win+up": ["win", "up"],
        "win+down": ["win", "down"]
    }

    # Spoken-friendly names -> shortcut
    aliases = {
        "fullscreen": "f11",
        "full-screen": "f11",
        "maximize": "f11",
        "maximise": "f11",
        "maximizewindow": "win+up",
        "minimizewindow": "win+down",
        "refresh": "f5",
    }

    shortcut = str(keys).lower().replace(" ", "")
    shortcut = aliases.get(shortcut, shortcut)

    if shortcut not in allowed:
        return "Shortcut is not in the approved list."

    try:
        import pyautogui
        pyautogui.hotkey(*allowed[shortcut])
        return f"Pressed {shortcut}."
    except Exception as exc:
        return f"Keyboard error: {exc}"


@tool(description="Read the current clipboard text.")
def get_clipboard():
    """Read clipboard text."""
    try:
        import pyperclip
        return pyperclip.paste()
    except Exception:
        return "Install pyperclip to read the clipboard."


@tool(description="Copy text to the clipboard.")
def set_clipboard(text: str):
    """Write text to clipboard."""
    try:
        import pyperclip
        pyperclip.copy(str(text))
        return "Text copied to clipboard."
    except Exception:
        return "Install pyperclip to write to the clipboard."


# ============================================================
# WINDOWS SECURITY AND POWER
# ============================================================

@tool(description="Lock the Windows workstation.")
def lock_screen():
    """Lock the current Windows session."""
    if not IS_WIN:
        return "This feature is configured for Windows."

    try:
        subprocess.Popen(
            ["rundll32.exe", "user32.dll,LockWorkStation"],
            shell=False
        )
        return "Locking workstation."
    except Exception as exc:
        return f"Lock error: {exc}"


@tool(description="Close the JARVIS application.")
def close_jarvis():
    """Request JARVIS application closure."""
    if not confirm("Close JARVIS?"):
        return "JARVIS close cancelled."

    # Graceful close through the GUI; hard exit only if the GUI is unreachable.
    try:
        if _bus is not None and hasattr(_bus, "quit_requested"):
            _bus.quit_requested.emit()
            return "Closing JARVIS."
    except Exception:
        pass
    os._exit(0)


@tool(description="Power actions are intentionally disabled.")
def power_action(action: str):
    """Shutdown and restart actions are disabled for safety."""
    return (
        "Power actions are disabled in this version. "
        "Use Windows power controls manually."
    )


@tool(description="Cancel a pending Windows shutdown.")
def cancel_shutdown():
    """Cancel a scheduled Windows shutdown."""
    if not IS_WIN:
        return "This feature is configured for Windows."

    if not confirm("Cancel pending Windows shutdown?"):
        return "Cancelled."

    try:
        subprocess.Popen(["shutdown", "/a"], shell=False)
        return "Shutdown cancellation requested."
    except Exception as exc:
        return f"Error: {exc}"


# ============================================================
# TERMINAL COMMANDS
# ============================================================

@tool(description="Run an approved read-only terminal command.")
def run_terminal_command(command: str):
    """
    Run a restricted set of read-only commands.

    Arbitrary shell execution is intentionally not supported.
    """
    command = str(command).strip()

    allowed_commands = {
        "whoami": ["whoami"],
        "hostname": ["hostname"],
        "ipconfig": ["ipconfig"],
        "ipconfig /all": ["ipconfig", "/all"],
        "systeminfo": ["systeminfo"],
        "tasklist": ["tasklist"],
        "ver": ["cmd.exe", "/c", "ver"],
        "date /t": ["cmd.exe", "/c", "date", "/t"],
        "time /t": ["cmd.exe", "/c", "time", "/t"],
        "python --version": ["python", "--version"],
        "py --version": ["py", "--version"],
        "java -version": ["java", "-version"],
        "git --version": ["git", "--version"],
        "node --version": ["node", "--version"],
        "npm --version": ["npm", "--version"]
    }

    normalized = re.sub(r"\s+", " ", command.lower())

    if normalized not in allowed_commands:
        return (
            "Command not allowed. Available commands: "
            + ", ".join(allowed_commands.keys())
        )

    try:
        result = subprocess.run(
            allowed_commands[normalized],
            capture_output=True,
            text=True,
            timeout=20,
            shell=False
        )

        output = (result.stdout or "") + (result.stderr or "")

        return output.strip()[:8000] or "Command completed."

    except subprocess.TimeoutExpired:
        return "Command timed out."
    except Exception as exc:
        return f"Terminal error: {exc}"


# ============================================================
# FILE AND FOLDER CONTROL
# ============================================================

@tool(description="List files in a folder.")
def list_folder(path: str = "."):
    """List files and folders."""
    try:
        folder = Path(path).expanduser().resolve()

        if not folder.is_dir():
            return "Folder does not exist."

        items = []

        for item in list(folder.iterdir())[:100]:
            kind = "DIR" if item.is_dir() else "FILE"
            items.append(f"[{kind}] {item.name}")

        return "\n".join(items) or "Folder is empty."

    except Exception as exc:
        return f"Folder error: {exc}"


@tool(description="Read a text file.")
def read_text_file(path: str):
    """Read a text file with a size limit."""
    try:
        file_path = Path(path).expanduser().resolve()

        if not file_path.is_file():
            return "File not found."

        if file_path.stat().st_size > 1_000_000:
            return "File is too large. Maximum size is 1 MB."

        return file_path.read_text(
            encoding="utf-8",
            errors="replace"
        )[:15000]

    except Exception as exc:
        return f"File read error: {exc}"


@tool(description="Write text to a file after confirmation.")
def write_text_file(path: str, content: str):
    """Write text to a file."""
    try:
        file_path = Path(path).expanduser().resolve()

        if file_path.exists() and file_path.is_dir():
            return "The destination is a directory."

        if not confirm(f"Write or overwrite file: {file_path}?"):
            return "File write cancelled."

        file_path.parent.mkdir(parents=True, exist_ok=True)

        file_path.write_text(
            str(content),
            encoding="utf-8"
        )

        return f"File saved: {file_path}"

    except Exception as exc:
        return f"File write error: {exc}"


@tool(description="Open a file or folder.")
def open_path(path: str):
    """Open a file or folder using the operating system."""
    try:
        target = Path(path).expanduser().resolve()

        if not target.exists():
            return "Path does not exist."

        if IS_WIN:
            os.startfile(str(target))
        elif IS_MAC:
            subprocess.Popen(["open", str(target)], shell=False)
        else:
            subprocess.Popen(["xdg-open", str(target)], shell=False)

        return f"Opening {target}."

    except Exception as exc:
        return f"Open error: {exc}"


# ============================================================
# SYSTEM MONITORING
# ============================================================

@tool(description="Get CPU, RAM, disk, battery and network information.")
def get_system_status():
    """Return system telemetry."""
    try:
        cpu = psutil.cpu_percent(interval=0.5)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage(os.path.abspath(os.sep))
        battery = psutil.sensors_battery()

        net = psutil.net_io_counters()

        result = {
            "computer": platform.node(),
            "operating_system": platform.platform(),
            "processor": platform.processor(),
            "cpu_percent": cpu,
            "ram_percent": memory.percent,
            "ram_used_gb": round(memory.used / (1024 ** 3), 2),
            "ram_total_gb": round(memory.total / (1024 ** 3), 2),
            "disk_percent": disk.percent,
            "disk_used_gb": round(disk.used / (1024 ** 3), 2),
            "disk_total_gb": round(disk.total / (1024 ** 3), 2),
            "network_sent_mb": round(net.bytes_sent / (1024 ** 2), 2),
            "network_received_mb": round(net.bytes_recv / (1024 ** 2), 2),
            "battery_percent": (
                battery.percent if battery else None
            ),
            "timestamp": datetime.datetime.now().isoformat()
        }

        try:
            temps = psutil.sensors_temperatures()
            result["temperature_sensors"] = {
                name: [
                    {
                        "label": entry.label,
                        "current": entry.current
                    }
                    for entry in entries
                ]
                for name, entries in temps.items()
            }
        except Exception:
            result["temperature_sensors"] = "Unavailable"

        return json.dumps(result, indent=2)

    except Exception as exc:
        return f"System status error: {exc}"


@tool(description="Show the top running processes.")
def get_top_processes(limit: int = 10):
    """Return processes ordered by CPU usage."""
    limit = max(1, min(30, int(limit)))

    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "cpu_percent", "memory_percent"]
    ):
        try:
            processes.append(process.info)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    processes.sort(
        key=lambda item: item.get("cpu_percent") or 0,
        reverse=True
    )

    return json.dumps(processes[:limit], indent=2)


@tool(description="Terminate a process after confirmation.")
def kill_process(pid: int):
    """Terminate a process by PID."""
    pid = int(pid)

    if pid <= 0 or pid == os.getpid():
        return "Invalid or protected process ID."

    try:
        process = psutil.Process(pid)

        if not confirm(
            f"Terminate process {process.name()} (PID {pid})?"
        ):
            return "Process termination cancelled."

        process.terminate()

        try:
            process.wait(timeout=5)
        except psutil.TimeoutExpired:
            return "Process did not stop in time."

        return f"Process {pid} terminated."

    except psutil.NoSuchProcess:
        return "Process does not exist."
    except psutil.AccessDenied:
        return "Access denied."
    except Exception as exc:
        return f"Process error: {exc}"


# ============================================================
# TIMERS
# ============================================================

_timers = {}
_timer_lock = threading.Lock()


@tool(description="Set a timer in seconds.")
def set_timer(seconds: int, message: str = "Timer finished"):
    """Create a background timer."""
    seconds = max(1, min(86400, int(seconds)))

    timer_id = str(int(time.time() * 1000))

    def finished():
        _log(f"TIMER: {message}")

        with _timer_lock:
            _timers.pop(timer_id, None)

    timer = threading.Timer(seconds, finished)
    timer.daemon = True

    with _timer_lock:
        _timers[timer_id] = timer

    timer.start()

    return f"Timer started for {seconds} seconds. ID: {timer_id}"


@tool(description="Cancel a timer using its ID.")
def cancel_timer(timer_id: str):
    """Cancel a running timer."""
    with _timer_lock:
        timer = _timers.pop(str(timer_id), None)

    if timer is None:
        return "Timer not found."

    timer.cancel()
    return "Timer cancelled."


# ============================================================
# WEATHER
# ============================================================

@tool(description="Get current weather for a city.")
def get_weather(city: str = "Colombo"):
    """Get weather using wttr.in."""
    try:
        city = str(city).strip()

        if not city:
            return "City is required."

        url = f"https://wttr.in/{quote(city)}"

        response = requests.get(
            url,
            params={"format": "j1"},
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT
        )

        response.raise_for_status()
        data = response.json()

        current = data["current_condition"][0]

        return json.dumps({
            "city": city,
            "temperature_c": current.get("temp_C"),
            "feels_like_c": current.get("FeelsLikeC"),
            "humidity": current.get("humidity"),
            "wind_kmph": current.get("windspeedKmph"),
            "description": current.get("weatherDesc", [{}])[0].get("value")
        }, indent=2)

    except Exception as exc:
        return f"Weather error: {exc}"


# ============================================================
# NEWS
# ============================================================

@tool(description="Get recent news headlines.")
def get_news():
    """Get headlines from Google News RSS."""
    try:
        url = "https://news.google.com/rss?hl=en-US&gl=US&ceid=US:en"

        xml_data = _get_text(url)
        root = ET.fromstring(xml_data)

        headlines = []

        for item in root.findall(".//item")[:10]:
            title = item.findtext("title", "")
            link = item.findtext("link", "")
            headlines.append({
                "title": title,
                "url": link
            })

        return json.dumps(headlines, indent=2)

    except Exception as exc:
        return f"News error: {exc}"


def fetch_world_headlines(limit=5):
    """Return the top world-news headline titles as a plain list (startup briefing)."""
    url = "https://news.google.com/rss/headlines/section/topic/WORLD?hl=en-US&gl=US&ceid=US:en"
    root = ET.fromstring(_get_text(url))
    titles = []
    for item in root.findall(".//item"):
        title = (item.findtext("title", "") or "").strip()
        if title:
            titles.append(title)
        if len(titles) >= int(limit):
            break
    return titles


# ============================================================
# KNOWLEDGE AND INFORMATION
# ============================================================

@tool(description="Get a Wikipedia summary.")
def wikipedia_summary(topic: str):
    """Get a short Wikipedia summary."""
    try:
        topic = str(topic).strip()

        if not topic:
            return "Topic is required."

        url = (
            "https://en.wikipedia.org/api/rest_v1/page/summary/"
            + quote(topic.replace(" ", "_"))
        )

        data = _get_json(url)

        return data.get("extract", "No summary found.")

    except Exception as exc:
        return f"Wikipedia error: {exc}"


@tool(description="Define an English word.")
def define_word(word: str):
    """Look up an English dictionary definition."""
    try:
        word = str(word).strip()

        if not word:
            return "Word is required."

        url = (
            "https://api.dictionaryapi.dev/api/v2/entries/en/"
            + quote(word)
        )

        data = _get_json(url)

        definitions = []

        for meaning in data[0].get("meanings", []):
            part = meaning.get("partOfSpeech", "")

            for item in meaning.get("definitions", [])[:3]:
                definitions.append({
                    "part_of_speech": part,
                    "definition": item.get("definition"),
                    "example": item.get("example")
                })

        return json.dumps(definitions, indent=2)

    except Exception as exc:
        return f"Dictionary error: {exc}"


@tool(description="Tell a random joke.")
def tell_joke():
    """Get a random joke."""
    try:
        data = _get_json(
            "https://official-joke-api.appspot.com/random_joke"
        )

        return f"{data.get('setup')} — {data.get('punchline')}"

    except Exception as exc:
        return f"Joke error: {exc}"


# ============================================================
# CURRENCY AND CRYPTO
# ============================================================

@tool(description="Convert currency using the latest available exchange rate.")
def convert_currency(amount: float, base: str, target: str):
    """Convert one currency into another."""
    try:
        amount = float(amount)
        base = str(base).upper().strip()
        target = str(target).upper().strip()

        if not re.fullmatch(r"[A-Z]{3}", base):
            return "Invalid base currency."

        if not re.fullmatch(r"[A-Z]{3}", target):
            return "Invalid target currency."

        data = _get_json(
            f"https://open.er-api.com/v6/latest/{base}"
        )

        if data.get("result") != "success":
            return "Currency service returned an error."

        rate = data["rates"].get(target)

        if rate is None:
            return f"Currency {target} is not available."

        converted = amount * rate

        return json.dumps({
            "amount": amount,
            "base": base,
            "target": target,
            "rate": rate,
            "converted_amount": round(converted, 2)
        }, indent=2)

    except Exception as exc:
        return f"Currency error: {exc}"


@tool(description="Get a cryptocurrency price.")
def crypto_price(coin: str = "bitcoin"):
    """Get a cryptocurrency price in USD."""
    try:
        coin = str(coin).lower().strip()

        if not re.fullmatch(r"[a-z0-9-]+", coin):
            return "Invalid cryptocurrency identifier."

        data = _get_json(
            "https://api.coingecko.com/api/v3/simple/price",
            params={
                "ids": coin,
                "vs_currencies": "usd"
            }
        )

        if coin not in data:
            return f"No price found for {coin}."

        return json.dumps(data, indent=2)

    except Exception as exc:
        return f"Crypto error: {exc}"


# ============================================================
# NETWORK INFORMATION
# ============================================================

@tool(description="Get local network information.")
def get_network_status():
    """Get local IP and network interface information."""
    try:
        hostname = socket.gethostname()

        try:
            local_ip = socket.gethostbyname(hostname)
        except Exception:
            local_ip = "Unavailable"

        interfaces = {}

        for name, addresses in psutil.net_if_addrs().items():
            interfaces[name] = [
                {
                    "address": address.address,
                    "family": str(address.family)
                }
                for address in addresses
            ]

        counters = psutil.net_io_counters()

        return json.dumps({
            "hostname": hostname,
            "local_ip": local_ip,
            "interfaces": interfaces,
            "bytes_sent": counters.bytes_sent,
            "bytes_received": counters.bytes_recv
        }, indent=2)

    except Exception as exc:
        return f"Network error: {exc}"


@tool(description="Get public IP information.")
def get_ip_info():
    """Get public IP and approximate network location."""
    try:
        return json.dumps(
            _get_json("http://ip-api.com/json/"),
            indent=2
        )
    except Exception as exc:
        return f"IP information error: {exc}"


# ============================================================
# UTILITY
# ============================================================

@tool(description="Get the current date and time.")
def get_datetime():
    """Get current local date and time."""
    now = datetime.datetime.now()

    return json.dumps({
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "day": now.strftime("%A"),
        "timezone": time.tzname
    }, indent=2)


@tool(description="Calculate a basic mathematical expression.")
def calculate(expression: str):
    """
    Evaluate basic arithmetic only.

    No Python eval or arbitrary code execution.
    """
    expression = str(expression).strip()

    if len(expression) > 100:
        return "Expression is too long."

    if not re.fullmatch(r"[0-9+\-*/(). %]+", expression):
        return "Only basic arithmetic is supported."

    try:
        import ast
        import operator

        operators = {
            ast.Add: operator.add,
            ast.Sub: operator.sub,
            ast.Mult: operator.mul,
            ast.Div: operator.truediv,
            ast.Mod: operator.mod,
            ast.Pow: operator.pow,
            ast.USub: operator.neg,
            ast.UAdd: operator.pos
        }

        def evaluate(node):
            if isinstance(node, ast.Expression):
                return evaluate(node.body)

            if isinstance(node, ast.Constant):
                if isinstance(node.value, (int, float)):
                    return node.value
                raise ValueError("Invalid number")

            if isinstance(node, ast.BinOp):
                operation = operators.get(type(node.op))

                if operation is None:
                    raise ValueError("Unsupported operator")

                left = evaluate(node.left)
                right = evaluate(node.right)

                if isinstance(node.op, ast.Pow) and abs(right) > 10:
                    raise ValueError("Exponent too large")

                return operation(left, right)

            if isinstance(node, ast.UnaryOp):
                operation = operators.get(type(node.op))

                if operation is None:
                    raise ValueError("Unsupported operator")

                return operation(evaluate(node.operand))

            raise ValueError("Unsupported expression")

        tree = ast.parse(expression, mode="eval")
        result = evaluate(tree)

        return str(result)

    except Exception as exc:
        return f"Calculation error: {exc}"


# ============================================================
# TOOL INFORMATION
# ============================================================

def get_tool_names():
    """Return all registered tool names."""
    return [item.tool_name for item in TOOLS]


def get_tool_descriptions():
    """Return tool names and descriptions."""
    return [
        {
            "name": item.tool_name,
            "description": item.description
        }
        for item in TOOLS
    ]


def execute_tool(name, **kwargs):
    """Execute a registered tool by name."""
    for registered_tool in TOOLS:
        if registered_tool.tool_name == name:
            return registered_tool(**kwargs)

    return f"Unknown tool: {name}"


if __name__ == "__main__":
    print("=" * 55)
    print(" J.A.R.V.I.S. v42 — SYSTEM TOOL REGISTRY")
    print("=" * 55)

    for index, item in enumerate(TOOLS, start=1):
        print(f"{index:02d}. {item.tool_name}")

    print("-" * 55)
    print(f"Total registered tools: {len(TOOLS)}")
    print("Module loaded successfully.")
