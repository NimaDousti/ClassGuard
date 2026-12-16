# ClassGuard

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6?logo=windows)](https://github.com/NimaDousti/ClassGuard)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Version](https://img.shields.io/badge/version-1.0.0-22c55e)](https://github.com/NimaDousti/ClassGuard/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**ClassGuard** is a lightweight, crash-safe, **Always-on-Top** live status HUD for Windows designed for instructors, lecturers, and online presenters.

When teaching or presenting in **Fullscreen PowerPoint / PDF**, it is easy to miss that your internet connection dropped, your Windows microphone is muted, your audio is clipping, your screen share stopped unexpectedly, or your laptop charger came unplugged. ClassGuard floats unobtrusively above fullscreen slides—without stealing keyboard or mouse focus—and alerts you the instant something goes wrong.

### Direct Download (Windows 10 / 11)

[![Download Installer](https://img.shields.io/badge/⬇_Download_Installer-ClassGuard__Setup.exe-22c55e?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/NimaDousti/ClassGuard/releases/download/v1.0.0/ClassGuard_Setup.exe)
[![Download Portable](https://img.shields.io/badge/⬇_Portable_EXE-ClassGuard.exe-0ea5e9?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/NimaDousti/ClassGuard/releases/download/v1.0.0/ClassGuard.exe)

---

## Key Features

- **Fast Pre-Class System Check**  
  Runs a quick 3-second diagnostic on launch verifying Internet connectivity, Wi-Fi signal strength, Microphone availability & Windows OS mute status, and Battery state—automatically launching the HUD when everything is healthy.
- **Fullscreen-Proof Always-on-Top HUD**  
  Uses Win32 extended window styles (`WS_EX_TOPMOST | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`) and periodic topmost enforcement so the compact pill bar stays visible above Fullscreen PowerPoint slides without appearing in Alt-Tab or stealing focus.
- **Network & Wi-Fi Telemetry**  
  Continuously probes TCP reachability, rolling ping latency, packet loss ratio, and Windows Wi-Fi signal percentage (`netsh wlan`) without console popups.
- **Crash-Safe Microphone Monitor**  
  Monitors live input level (`%` / `dBFS`), audio clipping/distortion, sustained background noise, and Windows system-level microphone mute via MTA COM/WASAPI—with automatic reconnection when headsets or audio devices are hot-swapped.
- **Platform-Agnostic Screen Share & Call Detection**  
  Works across **Zoom, Google Meet, Microsoft Teams, Bale, Adobe Connect, Discord, Skype, Webex**, and major web browsers (`Chrome`, `Edge`, `Firefox`, `Brave`). Combines Win32 sharing-bar detection, Windows Microphone ConsentStore telemetry, and sustained upload stream monitoring—plus a clickable **Watch / Reset** pill on the HUD.
- **Clutter-Free Battery Guard**  
  Stays completely hidden on desktop PCs or when plugged into AC power, appearing automatically only when running on battery below warning/critical thresholds.
- **Visual & Audio Alerts**  
  Flashes the HUD border red on critical errors and plays short, cooldown-throttled audio cues (with a one-click `🔔` / `🔕` mute toggle).

---

## HUD Status Indicators

| Pill | Healthy (`OK`) | Warning (`WARN`) | Critical (`ERROR`) | Idle (`INFO`) |
| :--- | :--- | :--- | :--- | :--- |
| **Network** | `Net: 32ms` | `Net: Drop`, `Net: Loss 25%`, `WiFi: 40%`, high ping | `Net: Offline`, `WiFi: 20%!` | — |
| **Microphone** | `Mic: Ready`, `Mic: 68%` | `Mic: Clipping`, `Mic: High Noise`, `Mic: Reconnecting` | `Mic: Muted`, `Mic: Error` | — |
| **Screen Share** | `Screen: ON` | `Screen: Watch` *(manual watch armed)* | `Screen: Dropped!` *(click pill to reset)* | `Screen: OFF` |
| **Battery** | *(Hidden when plugged in / >20%)* | `Bat: 18%` *(≤20% unplugged)* | `Bat: 9%!` *(≤10% unplugged)* | — |

> **Tip:** Click the **`Screen`** pill on the HUD at any time to arm manual **Screen Watch** mode (`Screen: Watch`) or to acknowledge and reset a **`Screen: Dropped!`** alert. Drag anywhere on the HUD bar to reposition it on screen.

---

## Installation

### Option 1: Direct Download for Windows (Recommended)

Click below to download directly (or view all versions on the [**Releases**](https://github.com/NimaDousti/ClassGuard/releases) page):

- [**Download `ClassGuard_Setup.exe` (Windows Installer — Recommended)**](https://github.com/NimaDousti/ClassGuard/releases/download/v1.0.0/ClassGuard_Setup.exe) — Guided installer with options for Desktop shortcut, Start Menu shortcut, Launch at Windows startup, and standard Windows Settings / Control Panel uninstallation.
- [**Download `ClassGuard.exe` (Portable Executable)**](https://github.com/NimaDousti/ClassGuard/releases/download/v1.0.0/ClassGuard.exe) — Standalone portable executable (no installation or Python required).

### Option 2: Run from Source

**Requirements:** Windows 10 or Windows 11, Python 3.10+

```powershell
git clone https://github.com/NimaDousti/ClassGuard.git
cd ClassGuard

python -m venv .venv
.\.venv\Scripts\activate

pip install -r requirements.txt
python main.py
```

---

## Building Standalone Executables

To build both the portable `dist/ClassGuard.exe` and the GUI installer `dist/ClassGuard_Setup.exe` locally using PyInstaller:

```powershell
pip install -r requirements.txt pyinstaller
python build.py
```

---

## Configuration

Default thresholds and intervals are centralized in [`src/config.py`](src/config.py) inside the `AppConfig` dataclass:

- **Network:** `network_check_interval_sec` (`2.0s`), `latency_warn_ms` (`220ms`), `packet_loss_warn_ratio` (`25%`), `wifi_warn_percent` (`45%`), `wifi_error_percent` (`25%`)
- **Battery:** `battery_warn_percent` (`20%`), `battery_error_percent` (`10%`)
- **Microphone:** `clipping_threshold` (`0.92`), `noise_floor_warn_rms` (`0.14`), `noise_sustain_sec` (`4.0s`)
- **Screen Share:** `screenshare_active_kbps` (`65.0 KB/s`), `screenshare_drop_kbps` (`12.0 KB/s`), `screenshare_drop_sustain_sec` (`8.0s`)
- **Overlay HUD:** `overlay_opacity` (`0.92`), `topmost_refresh_ms` (`750ms`), `alert_cooldown_sec` (`12.0s`)

Crash diagnostics (if an unhandled fault ever occurs) are logged automatically to `%LOCALAPPDATA%\ClassGuard\crash.log`.

---

## Project Structure

```text
ClassGuard/
├── assets/
│   └── classguard.ico           # Application icon
├── installer/
│   ├── setup_gui.py             # Custom Tkinter Windows Setup Wizard
│   └── version_info.txt         # Windows executable version resource metadata
├── src/
│   ├── monitors/
│   │   ├── __init__.py          # HealthLevel enum & MonitorState model
│   │   ├── audio_monitor.py     # Crash-safe mic RMS, clipping, noise & WASAPI mute monitor
│   │   ├── battery_monitor.py   # Unplugged low-battery monitor
│   │   ├── call_monitor.py      # Active meeting process, UDP & mic-consent telemetry
│   │   ├── network_monitor.py   # TCP latency, packet loss & Wi-Fi signal monitor
│   │   └── screen_monitor.py    # Win32 + upload-stream screen share drop detector
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── overlay.py           # Always-on-Top draggable HUD overlay
│   │   └── precheck.py          # Pre-Class System Check window
│   ├── alerts.py                # Cooldown-managed audio alert player
│   └── config.py                # Centralized AppConfig thresholds & settings
├── build.py                     # Automated PyInstaller build script (EXE + Setup)
├── main.py                      # Application entry point
├── requirements.txt             # Python runtime dependencies
├── CHANGELOG.md                 # Release history
└── LICENSE                      # MIT License
```

---

## Author & License

Developed by **Nima Dousti** (`NimaDousti`).  
Licensed under the [MIT License](LICENSE).
