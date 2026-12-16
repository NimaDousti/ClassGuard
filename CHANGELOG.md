# Changelog

All notable changes to **ClassGuard** are documented in this file.

## [1.0.0] - 2026-12-14

### Added
- **Pre-Class System Check** dialog verifying Internet latency, Wi-Fi signal strength, Microphone availability/mute status, and Battery health before class begins.
- **Always-on-Top Overlay HUD** engineered with Win32 `WS_EX_TOPMOST | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW` flags to stay visible above Fullscreen PowerPoint presentations without stealing focus.
- **Network & Wi-Fi Monitor** with rolling TCP ping latency, packet loss calculation, and Windows Wi-Fi signal percentage monitoring.
- **Crash-Safe Audio Monitor** with real-time RMS/dBFS level display, clipping detection, sustained background noise alerts, MTA COM/WASAPI Windows mute detection, and automatic device hot-swap recovery.
- **Screen Share & Call Monitor** supporting Zoom, Google Meet, Microsoft Teams, Bale, Adobe Connect, Discord, Skype, Webex, and web browsers, with clickable manual Watch / Reset mode.
- **Clutter-Free Battery Monitor** that surfaces warnings only when unplugged and low/critical.
- **Windows Setup Wizard (`ClassGuard_Setup.exe`)** with Desktop/Start Menu shortcuts, optional Windows startup registration, and standard Windows uninstaller support.
