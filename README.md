# J.A.R.V.I.S. V42 — AI Desktop Assistant

![JARVIS](./assets/JARVIS%20Neon%20AI%20Command%20Emblem.webp)

**Your Personal AI-Powered Windows Desktop Assistant**

J.A.R.V.I.S. V42 is a Python-based desktop assistant designed to combine AI interaction, Windows system monitoring, desktop automation, productivity tools, and a futuristic graphical user interface.

The project brings together system telemetry, voice interaction, application control, online information, and utility tools in one desktop environment.

> This project was developed with assistance from AI tools. The architecture, implementation, configuration, and final project decisions are maintained by the project author.

---

## Table of Contents

- [About](#about)
- [Features](#features)
- [Interface](#interface)
- [Technology Stack](#technology-stack)
- [Project Architecture](#project-architecture)
- [Project Structure](#project-structure)
- [Requirements](#requirements)
- [Installation](#installation)
- [Environment Configuration](#environment-configuration)
- [Running JARVIS](#running-jarvis)
- [Available Tools](#available-tools)
- [Terminal Commands](#terminal-commands)
- [Security and Privacy](#security-and-privacy)
- [Troubleshooting](#troubleshooting)
- [Future Improvements](#future-improvements)
- [AI-Assisted Development](#ai-assisted-development)
- [License](#license)
- [Author](#author)

---

## About

J.A.R.V.I.S. V42 is a personal Windows desktop assistant built with Python.

It is designed to provide a central interface for:

- AI-powered conversations.
- System performance monitoring.
- Windows application management.
- Keyboard and desktop automation.
- File and folder operations.
- Network information.
- Weather and online information.
- Productivity utilities.
- Voice interaction and assistant status monitoring.

The system uses a modular tool architecture so that individual capabilities can be maintained and extended.

## Features

### 1. AI Assistant

- AI-powered assistant architecture.
- Natural-language interaction.
- Tool registration and execution.
- Assistant activity states.
- Listening, thinking, and speaking indicators.
- Optional AI API integration.

### 2. Futuristic JARVIS Interface

- Dark futuristic interface.
- Animated circular HUD.
- Neon-inspired visual elements.
- Listening, thinking, and speaking states.
- Microphone control.
- Command-line interface.
- System information panels.
- Network and telemetry indicators.

### 3. System Monitoring

Monitor important Windows system information:

- CPU usage.
- RAM usage.
- Disk usage.
- Battery status.
- Network traffic.
- Temperature sensors, when supported.
- Running processes.
- System uptime.

### 4. Windows Desktop Control

- Open applications.
- Close applications.
- Open websites.
- Search Google.
- Open YouTube.
- Control system volume.
- Mute and unmute.
- Media controls.
- Adjust screen brightness where supported.
- Take screenshots.
- Lock Windows.
- Keyboard shortcuts.
- Clipboard operations.

### 5. File and Folder Management

- List directory contents.
- Read text files.
- Write text files with confirmation.
- Open files and folders.
- Inspect selected file paths.

### 6. Terminal and Process Tools

- Approved read-only terminal commands.
- Windows system information.
- Network configuration information.
- Process listing.
- Process termination with confirmation.

Dangerous shutdown and restart operations are intentionally disabled in the current tool implementation.

### 7. Online Information

Depending on network availability:

- Weather information.
- Google News RSS.
- Wikipedia search.
- Dictionary definitions.
- Jokes.
- Currency conversion.
- Cryptocurrency prices.
- Public IP information.
- Local date and time.

### 8. Productivity Tools

- Timers.
- Arithmetic calculator.
- Date and time utilities.
- Web browsing.
- Quick searches.
- Command shortcuts.

---

## Interface

The J.A.R.V.I.S. interface is designed around a futuristic AI command-center concept.

Main visual components:

| Component | Description |
|---|---|
| Core HUD | Animated assistant visualization |
| Header Bar | Status, date, hostname and uptime |
| Telemetry Panels | CPU, RAM, storage and network |
| Weather Panel | Current weather information |
| CLI Panel | Text-based command interaction |
| Media Panel | Media and playback controls |
| Microphone Button | Voice interaction control |
| Activity Indicators | Listening, thinking and speaking states |

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| PyQt | Desktop graphical interface |
| psutil | System monitoring |
| Requests | HTTP requests and online APIs |
| PyAutoGUI | Desktop and keyboard automation |
| PyCAW | Windows audio control |
| comtypes | Windows COM integration |
| Screen Brightness Control | Display brightness |
| Pyperclip | Clipboard management |
| Gemini API | Optional AI integration |

Some dependencies are optional and depend on the features enabled in your installation.

---

## Project Architecture

The application follows a modular architecture.

```text
              J.A.R.V.I.S. V42
                      |
          +-----------+-----------+
          |                       |
      GUI Interface          Assistant Core
          |                       |
     +----+-----+                 |
     |          |                 |
   Core HUD   Telemetry       Tool Manager
     |          |                 |
     |       System Data      jarvis_tools.py
     |                            |
     +----------------------------+
                  |
          Windows / Internet
                  |
       +----------+----------+
       |          |          |
     System     APIs      Applications
```

### Main Components

**jarvis.py**

- Main desktop application.
- PyQt interface.
- Header and core HUD.
- Event bus initialization.
- Telemetry worker.
- Weather worker.
- CLI integration.
- Microphone controls.
- Confirmation handling.

**jarvis_tools.py**

- Tool registration system.
- Application management.
- System monitoring.
- File operations.
- Network utilities.
- Online information.
- Calculator and productivity tools.
- Process management.

---

## Project Structure

Example project structure:

```text
JARVIS-V42/
│
├── jarvis.py
├── jarvis_tools.py
│
├── assets/
│   ├── JARVIS_Neon_AI_Command_Emblem.webp
│
├── .env
├── .env.example
├── .gitignore
│
├── requirements.txt
├── README.md
├── LICENSE
```

Adjust this structure to match the actual files in your repository.

---

## Requirements

Recommended environment:

- Windows 10 or Windows 11.
- Python 3.10 or later.
- Internet connection for online services.
- Microphone for voice features.
- API keys for optional external AI and weather services.

Check your Python installation:

```bash
python --version
```

---

## Installation

### Step 1 — Clone the repository

```bash
git clone --branch V42 https://github.com/lax-2020com69/Projects.git
```

Enter the repository:

```bash
cd Projects
```

If the JARVIS files are inside a subfolder, enter that folder before continuing.

### Step 2 — Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Or Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

### Step 3 — Install dependencies

Install the core packages:

```bash
pip install psutil requests PyQt6
```

Optional packages, depending on enabled features:

```bash
pip install pyautogui pycaw comtypes screen-brightness-control pyperclip python-dotenv
```

If your project uses a different PyQt version, install the version required by your source code.

### Step 4 — Configure environment variables

Copy `.env.example` to `.env`.

```powershell
Copy-Item .env.example .env
```

Open `.env` and enter your own API keys.

See [Environment Configuration](#environment-configuration).

### Step 5 — Run J.A.R.V.I.S.

```bash
python jarvis.py
```

---

## Environment Configuration

J.A.R.V.I.S. V42 uses environment variables to configure AI services, voice synthesis, weather information, and assistant preferences.

Create a file named `.env` in the project root.

### Complete .env Configuration

```env
# ==========================================
# J.A.R.V.I.S. V42 CONFIGURATION
# ==========================================

# GEMINI AI
GEMINI_API_KEY=gemini-api-key
GEMINI_MODEL=gemini-3.5-flash-lite

# FISH AUDIO
FISH_API_KEY=fish-api-key
FISH_MODEL_ID=s3-pro-free
FISH_VOICE_ID=voice-id

# JARVIS SETTINGS
AUTO_SPEAK=true
USER_NAME=username
WEATHER_CITY=Colombo
SPEECH_LANGUAGE=en-US

# DESKTOP SHORTCUT
SHORTCUT_CREATED=false

# WEATHER API
OPENWEATHER_API_KEY=openweather-api-key
```

### Python Environment Integration

Install the environment loader:

```bash
pip install python-dotenv
```

Load environment variables in Python:

```python
import os
from dotenv import load_dotenv

load_dotenv()

# Gemini AI
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)

# Fish Audio
FISH_API_KEY = os.getenv("FISH_API_KEY", "")
FISH_MODEL_ID = os.getenv("FISH_MODEL_ID", "s3-pro-free")
FISH_VOICE_ID = os.getenv("FISH_VOICE_ID", "")

# JARVIS Settings
AUTO_SPEAK = os.getenv("AUTO_SPEAK", "true").lower() == "true"
USER_NAME = os.getenv("USER_NAME", "User")
WEATHER_CITY = os.getenv("WEATHER_CITY", "Colombo")
SPEECH_LANGUAGE = os.getenv("SPEECH_LANGUAGE", "en-US")

# Desktop Shortcut
SHORTCUT_CREATED = os.getenv(
    "SHORTCUT_CREATED", "false"
).lower() == "true"

# Weather API
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY", "")
```

### Configuration Reference

| Variable | Purpose |
|---|---|
| `GEMINI_API_KEY` | Gemini API authentication |
| `GEMINI_MODEL` | Gemini AI model |
| `FISH_API_KEY` | Fish Audio authentication |
| `FISH_MODEL_ID` | Fish Audio model |
| `FISH_VOICE_ID` | Selected AI voice |
| `AUTO_SPEAK` | Automatic voice responses |
| `USER_NAME` | Assistant user name |
| `WEATHER_CITY` | Default weather location |
| `SPEECH_LANGUAGE` | Speech language |
| `SHORTCUT_CREATED` | Desktop shortcut status |
| `OPENWEATHER_API_KEY` | OpenWeather API authentication |

### API Services

| Service | Purpose |
|---|---|
| Google Gemini | AI conversations |
| Fish Audio | AI voice generation |
| OpenWeatherMap | Weather information |

### Security Recommendations

- Never publish your actual API keys.
- Never commit `.env` to GitHub.
- Keep `.env.example` with placeholder values.
- Validate API keys before initializing integrations.
- Handle API errors and network timeouts safely.

Add the following to `.gitignore`:

```gitignore
.env
.venv/
__pycache__/
*.pyc
```

**Important:** These configuration names must match the environment variables used by your Python source code. Replace all placeholder credentials with your actual API credentials.

```python
import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENWEATHERMAP_API_KEY = os.getenv(
    "OPENWEATHERMAP_API_KEY", ""
)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "")
WEATHER_CITY = os.getenv("WEATHER_CITY", "")
```

Install the environment loader if needed:

```bash
pip install python-dotenv
```

Your application must also pass the relevant API keys to the corresponding API clients.

### API Services

| Service | Purpose |
|---|---|
| Gemini | Optional AI integration |
| OpenWeatherMap | Optional weather integration |
| wttr.in | Weather fallback |
| Google News RSS | News information |
| Wikipedia | Knowledge lookup |
| Dictionary API | Word definitions |
| ExchangeRate API | Currency information |
| CoinGecko | Cryptocurrency prices |

Some services may work without an API key, while others require registration and credentials.

---

## Running JARVIS

Start the application:

```bash
python jarvis.py
```

The application initializes its interface, tool registry, telemetry, and background workers.

Use the microphone control to enable or disable voice interaction if supported by your configuration.

---

## Available Tools

The `jarvis_tools.py` module provides a tool registry.

### System Tools

- CPU information.
- Memory information.
- Disk information.
- Battery information.
- Network information.
- Temperature sensors.
- Process information.

### Desktop Tools

- Open applications.
- Close applications.
- Open websites.
- Search the web.
- Open YouTube.
- Volume control.
- Mute control.
- Media control.
- Brightness control.
- Screenshot capture.
- Keyboard typing.
- Keyboard shortcuts.
- Clipboard management.
- Windows lock.

### File Tools

- List folders.
- Read text files.
- Write text files.
- Open file paths.

### Online Tools

- Weather.
- News.
- Wikipedia.
- Dictionary.
- Currency conversion.
- Cryptocurrency prices.
- IP information.

### Utility Tools

- Calculator.
- Timers.
- Date and time.
- Joke service.

Use the tool registry to inspect available functions:

```python
from jarvis_tools import (
    get_tool_names,
    get_tool_descriptions
)

print(get_tool_names())
print(get_tool_descriptions())
```

Execute a registered tool:

```python
from jarvis_tools import execute_tool

result = execute_tool("tool_name", {})
print(result)
```

Use the actual registered tool name and required arguments.

---

## Terminal Commands

The J.A.R.V.I.S. command-line interface includes shortcuts such as:

| Command | Purpose |
|---|---|
| `/help` | Display available commands |
| `/stats` | Show system statistics |
| `/mic` | Toggle microphone |
| `/tools` | Display available tools |
| `/shortcut` | Desktop shortcut functionality |
| `/clear` | Clear the command interface |
| `/time` | Display current time |

---

## Security and Privacy

J.A.R.V.I.S. can interact with your local Windows environment. Use its tools carefully.

Security considerations:

- Do not expose API keys.
- Do not commit your `.env` file.
- Require confirmation before sensitive actions.
- Keep terminal commands restricted to an approved allowlist.
- Avoid executing untrusted scripts.
- Review file operations before running them.
- Do not expose private system information.
- Keep dependencies updated.

Some actions, including writing files and terminating processes, require user confirmation.

**Developer note:** The current shared confirmation queue should be upgraded to request-ID-based confirmation handling before supporting multiple simultaneous confirmation requests. Run confirmation-dependent operations in background workers so the GUI does not freeze.

---

## Troubleshooting

### Python command not recognized

Install Python and enable the option to add Python to PATH.

### Module not found

Install the missing dependency:

```bash
pip install package_name
```

### API not working

Check:

- API key validity.
- Environment variable names.
- Internet connection.
- API provider availability.
- Request limits.

### Weather unavailable

Check your network connection and weather provider configuration. The fallback service may also be temporarily unavailable.

### Microphone not working

Check Windows microphone permissions and the selected input device.

### Brightness control unavailable

Some monitors and Windows configurations do not support programmatic brightness adjustment.

### System temperature unavailable

Temperature sensor availability depends on hardware and operating system support.

### Application freezes

Avoid running long-running tools directly on the GUI thread. Use background workers for network requests, file operations, and confirmation-dependent tasks.

---

## Future Improvements

Potential future development:

- Improved AI memory.
- More robust voice recognition.
- Advanced speech synthesis.
- Request-ID-based confirmation manager.
- More system monitoring panels.
- Plugin-based tools.
- Custom automation workflows.
- Improved security controls.
- Better error reporting.
- Additional language support.

These are planned improvements, not a claim that every feature is already implemented.

---

## AI-Assisted Development

J.A.R.V.I.S. V42 was developed with assistance from AI tools.

AI assistance may have been used for:

- Code generation.
- Debugging.
- Architecture suggestions.
- Documentation.
- UI/UX ideas.
- Feature development.

The project author is responsible for reviewing, testing, integrating, and maintaining the published project.

AI assistance does not imply that every generated component is error-free or that third-party materials are owned by the project author.

---

## License

**Personal and Non-Commercial Use Only**

This project is intended for personal, educational, research, and other permitted non-commercial purposes.

The proposed software license is:

**PolyForm Noncommercial License 1.0.0**

Commercial use requires separate permission from the copyright holder.

Official license:

https://polyformproject.org/licenses/noncommercial/1.0.0/

See the repository's `LICENSE` file for the complete license terms.

Copyright © 2026 — Project author.

---

## Author

**J.A.R.V.I.S. V42**

Project: Personal AI Desktop Assistant

GitHub:

https://github.com/lax-2020com69/Projects/tree/V42

---

## Acknowledgements

- Python community.
- PyQt developers.
- Open-source library authors.
- External API providers.
- AI development tools.

**J.A.R.V.I.S. V42 — Your Personal AI Desktop Assistant.**
