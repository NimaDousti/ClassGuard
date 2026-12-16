import threading
import time
from typing import Callable, Optional
import winreg

import psutil

from src.config import AppConfig
from src.monitors import HealthLevel, MonitorState

MIC_CONSENT_ROOT = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"
)
MIC_CONSENT_NONPACKAGED = MIC_CONSENT_ROOT + r"\NonPackaged"

SELF_EXCLUSION_KEYWORDS = ("python", "ostad-guard", "ostadguard", "classguard")


class CallMonitor:
    """Lightweight background telemetry for upload rate and active call detection.

    Uses zero COM/WASAPI calls (avoiding multi-threaded COM crashes when calls
    switch Windows audio devices).
    """

    def __init__(self, config: AppConfig, on_update: Callable[[MonitorState], None]):
        self.config = config
        self.on_update = on_update
        self._stop_event = threading.Event()
        self._thread = None

        self._lock = threading.Lock()
        self._call_active_now = False
        self._latest_upload_kbps = 0.0
        self._last_net_sent: Optional[int] = None
        self._last_net_ts = 0.0
        self._udp_sustained_since: Optional[float] = None

    @property
    def is_call_active(self) -> bool:
        with self._lock:
            return self._call_active_now

    @property
    def latest_upload_kbps(self) -> float:
        with self._lock:
            return self._latest_upload_kbps

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _find_meeting_processes(self) -> list[psutil.Process]:
        matches = []
        keywords = self.config.meeting_process_keywords
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                name = (proc.info.get("name") or "").lower()
                if any(k in name for k in keywords):
                    matches.append(proc)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return matches

    def _scan_mic_key(self, reg_path: str) -> bool:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path) as root:
                index = 0
                while True:
                    try:
                        subkey_name = winreg.EnumKey(root, index)
                        index += 1
                    except OSError:
                        break

                    lower_name = subkey_name.lower()
                    if lower_name == "nonpackaged":
                        continue
                    if any(ex in lower_name for ex in SELF_EXCLUSION_KEYWORDS):
                        continue

                    try:
                        with winreg.OpenKey(root, subkey_name) as sub:
                            stop_time, _ = winreg.QueryValueEx(sub, "LastUsedTimeStop")
                            if int(stop_time) == 0:
                                return True
                    except OSError:
                        continue
        except OSError:
            pass
        return False

    def _is_external_app_using_mic(self) -> bool:
        return self._scan_mic_key(MIC_CONSENT_NONPACKAGED) or self._scan_mic_key(
            MIC_CONSENT_ROOT
        )

    def _measure_upload_kbps(self) -> float:
        now = time.monotonic()
        counters = psutil.net_io_counters()
        if self._last_net_sent is None or self._last_net_ts == 0.0:
            self._last_net_sent = counters.bytes_sent
            self._last_net_ts = now
            return 0.0

        dt = max(0.1, now - self._last_net_ts)
        delta_bytes = max(0, counters.bytes_sent - self._last_net_sent)
        self._last_net_sent = counters.bytes_sent
        self._last_net_ts = now
        return (delta_bytes / 1024.0) / dt

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                state = self._check_once()
                self.on_update(state)
            except Exception:
                pass
            self._stop_event.wait(self.config.call_check_interval_sec)

    def _check_once(self) -> MonitorState:
        now = time.monotonic()
        upload_kbps = self._measure_upload_kbps()
        procs = self._find_meeting_processes()

        udp_count = 0
        for p in procs:
            try:
                for conn in p.net_connections(kind="inet"):
                    if conn.type.name == "SOCK_DGRAM":
                        udp_count += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

        ext_mic_active = self._is_external_app_using_mic()

        if udp_count > 0 and upload_kbps >= 4.0:
            if self._udp_sustained_since is None:
                self._udp_sustained_since = now
        else:
            self._udp_sustained_since = None

        udp_call_active = (
            self._udp_sustained_since is not None
            and (now - self._udp_sustained_since >= 4.0)
        )

        call_active = ext_mic_active or udp_call_active

        with self._lock:
            self._latest_upload_kbps = upload_kbps
            self._call_active_now = call_active

        if call_active:
            return MonitorState(
                level=HealthLevel.OK,
                short_label=f"Call: Live ({int(upload_kbps)}KB/s)",
                detail=f"Active media stream ({upload_kbps:.1f} KB/s)",
            )

        return MonitorState(
            level=HealthLevel.INFO,
            short_label="Call: Idle",
            detail="No active call detected",
        )
