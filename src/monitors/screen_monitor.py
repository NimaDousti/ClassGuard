import threading
import time
from typing import Callable, Optional

from src.config import AppConfig
from src.monitors import HealthLevel, MonitorState
from src.monitors.call_monitor import CallMonitor

try:
    import win32gui
except Exception:
    win32gui = None


class ScreenShareMonitor:
    """Platform-agnostic Screen Share ON / OFF / Dropped detector.

    Combines:
    1. Specific Win32 screen-share control bar window titles (instant & accurate).
    2. Sustained high upload bandwidth during an active call (avoids false positives
       from short 1-2s background spikes).
    3. Click-to-reset / manual Screen Watch mode on the HUD pill.
    """

    def __init__(
        self,
        config: AppConfig,
        call_monitor: CallMonitor,
        on_update: Callable[[MonitorState], None],
    ):
        self.config = config
        self.call_monitor = call_monitor
        self.on_update = on_update
        self._stop_event = threading.Event()
        self._thread = None

        self._lock = threading.Lock()
        self._was_sharing = False
        self._manual_watch = False
        self._high_upload_since: Optional[float] = None
        self._drop_since: Optional[float] = None
        self._is_dropped = False

    def toggle_or_reset(self) -> None:
        """Called when the user clicks the Screen pill on the HUD."""
        with self._lock:
            if self._is_dropped:
                self._is_dropped = False
                self._was_sharing = False
                self._manual_watch = False
                self._high_upload_since = None
                self._drop_since = None
            else:
                self._manual_watch = not self._manual_watch
                if not self._manual_watch:
                    self._was_sharing = False
                    self._high_upload_since = None
                    self._drop_since = None
        self.on_update(self._check_once())

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _detect_share_window(self) -> bool:
        if win32gui is None:
            return False
        keywords = self.config.screenshare_window_keywords
        found = False

        def _enum_cb(hwnd, _extra):
            nonlocal found
            if found:
                return False
            try:
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                title = (win32gui.GetWindowText(hwnd) or "").strip().lower()
                if title and any(k in title for k in keywords):
                    found = True
                    return False
            except Exception:
                pass
            return True

        try:
            win32gui.EnumWindows(_enum_cb, None)
        except Exception:
            return False
        return found

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            state = self._check_once()
            self.on_update(state)
            self._stop_event.wait(self.config.screen_check_interval_sec)

    def _check_once(self) -> MonitorState:
        now = time.monotonic()
        share_window_found = self._detect_share_window()
        call_active = self.call_monitor.is_call_active
        upload_kbps = self.call_monitor.latest_upload_kbps

        with self._lock:
            if call_active and upload_kbps >= self.config.screenshare_active_kbps:
                if self._high_upload_since is None:
                    self._high_upload_since = now
            else:
                self._high_upload_since = None

            sustained_high_upload = (
                self._high_upload_since is not None
                and (now - self._high_upload_since >= self.config.screenshare_active_sustain_sec)
            )

            sharing_now = share_window_found or sustained_high_upload

            if sharing_now:
                self._was_sharing = True
                self._is_dropped = False
                self._drop_since = None
                return MonitorState(
                    level=HealthLevel.OK,
                    short_label="Screen: ON",
                    detail="Screen sharing is active",
                )

            if self._was_sharing or self._manual_watch:
                low_upload = upload_kbps < self.config.screenshare_drop_kbps
                if low_upload or not call_active:
                    if self._drop_since is None:
                        self._drop_since = now
                    elif now - self._drop_since >= self.config.screenshare_drop_sustain_sec:
                        self._is_dropped = True
                        return MonitorState(
                            level=HealthLevel.ERROR,
                            short_label="Screen: Dropped!",
                            detail="Screen share appears to have stopped! Click to reset.",
                        )
                else:
                    self._drop_since = None
                    return MonitorState(
                        level=HealthLevel.OK,
                        short_label="Screen: ON",
                        detail=f"Screen share stream active ({upload_kbps:.1f} KB/s)",
                    )

            if self._manual_watch and not self._was_sharing:
                return MonitorState(
                    level=HealthLevel.WARN,
                    short_label="Screen: Watch",
                    detail="Waiting for screen share stream (click to turn off watch)",
                )

        return MonitorState(
            level=HealthLevel.INFO,
            short_label="Screen: OFF",
            detail="No screen sharing detected (click to arm watch mode)",
        )
