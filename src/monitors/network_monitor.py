from collections import deque
import re
import socket
import subprocess
import threading
import time
from typing import Callable, Optional

from src.config import AppConfig
from src.monitors import HealthLevel, MonitorState

WIFI_SIGNAL_RE = re.compile(r"Signal\s*:\s*(\d+)\s*%", re.IGNORECASE)


def read_wifi_signal_percent() -> Optional[int]:
    """Reads current Windows Wi-Fi signal strength (%) without flashing a console."""
    try:
        res = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            timeout=2.0,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if res.returncode != 0 or not res.stdout:
            return None
        match = WIFI_SIGNAL_RE.search(res.stdout)
        if match:
            return int(match.group(1))
    except Exception:
        pass
    return None


class NetworkMonitor:
    """Checks TCP reachability, latency, packet loss, and Windows Wi-Fi signal strength."""

    def __init__(self, config: AppConfig, on_update: Callable[[MonitorState], None]):
        self.config = config
        self.on_update = on_update
        self._stop_event = threading.Event()
        self._thread = None
        self._recent_ok = deque(maxlen=config.history_window)
        self._recent_ms = deque(maxlen=config.history_window)
        self._last_wifi_check = 0.0
        self._wifi_pct = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _probe_once(self) -> tuple[bool, Optional[float], str]:
        for host, port in self.config.network_targets:
            t0 = time.perf_counter()
            try:
                with socket.create_connection(
                    (host, port), timeout=self.config.network_timeout_sec
                ):
                    elapsed_ms = (time.perf_counter() - t0) * 1000.0
                    return (True, elapsed_ms, host)
            except OSError:
                continue
        return (False, None, "")

    def _maybe_refresh_wifi(self) -> Optional[int]:
        now = time.monotonic()
        if now - self._last_wifi_check >= self.config.wifi_check_interval_sec:
            self._wifi_pct = read_wifi_signal_percent()
            self._last_wifi_check = now
        return self._wifi_pct

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            ok, latency_ms, host = self._probe_once()
            wifi_pct = self._maybe_refresh_wifi()
            self._recent_ok.append(ok)
            if ok and latency_ms is not None:
                self._recent_ms.append(latency_ms)

            state = self._evaluate(ok, latency_ms, host, wifi_pct)
            self.on_update(state)
            self._stop_event.wait(self.config.network_check_interval_sec)

    def _evaluate(
        self,
        last_ok: bool,
        last_ms: Optional[float],
        host: str,
        wifi_pct: Optional[int] = None,
    ) -> MonitorState:
        total = len(self._recent_ok)
        failures = sum(1 for x in self._recent_ok if not x)
        loss_ratio = failures / total if total else 0.0

        if not last_ok:
            recent_list = list(self._recent_ok)
            if len(recent_list) >= 2 and not recent_list[-1] and not recent_list[-2]:
                return MonitorState(
                    level=HealthLevel.ERROR,
                    short_label="Net: Offline",
                    detail="Internet connection is down",
                )
            return MonitorState(
                level=HealthLevel.WARN,
                short_label="Net: Drop",
                detail="Temporary network interruption detected",
            )

        if wifi_pct is not None and wifi_pct <= self.config.wifi_error_percent:
            return MonitorState(
                level=HealthLevel.ERROR,
                short_label=f"WiFi: {wifi_pct}%!",
                detail=f"Critical weak Wi-Fi signal ({wifi_pct}%)",
            )

        avg_ms = sum(self._recent_ms) / len(self._recent_ms) if self._recent_ms else 0.0
        ms_display = int(round(last_ms or avg_ms))

        if loss_ratio >= self.config.packet_loss_warn_ratio:
            return MonitorState(
                level=HealthLevel.WARN,
                short_label=f"Net: Loss {int(loss_ratio * 100)}%",
                detail=f"Packet loss detected ({int(loss_ratio * 100)}%)",
            )

        if wifi_pct is not None and wifi_pct <= self.config.wifi_warn_percent:
            return MonitorState(
                level=HealthLevel.WARN,
                short_label=f"WiFi: {wifi_pct}%",
                detail=f"Weak Wi-Fi signal ({wifi_pct}%, ping {ms_display}ms)",
            )

        if avg_ms >= self.config.latency_warn_ms:
            return MonitorState(
                level=HealthLevel.WARN,
                short_label=f"Net: {ms_display}ms",
                detail=f"High network latency ({ms_display}ms to {host})",
            )

        return MonitorState(
            level=HealthLevel.OK,
            short_label=f"Net: {ms_display}ms",
            detail=f"Connection stable ({ms_display}ms to {host})",
        )
