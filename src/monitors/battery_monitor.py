import threading
from typing import Callable, Optional

import psutil

from src.config import AppConfig
from src.monitors import HealthLevel, MonitorState


class BatteryMonitor:
    """Monitors laptop battery and emits warnings ONLY when unplugged and low.

    Emits None when battery is healthy/plugged-in/absent so the HUD stays clutter-free.
    """

    def __init__(
        self,
        config: AppConfig,
        on_update: Callable[[Optional[MonitorState]], None],
    ):
        self.config = config
        self.on_update = on_update
        self._stop_event = threading.Event()
        self._thread = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    @staticmethod
    def read_battery() -> tuple[Optional[int], Optional[bool]]:
        """Returns (percent, power_plugged) or (None, None) on desktop PCs."""
        try:
            bat = psutil.sensors_battery()
            if bat is None:
                return (None, None)
            return (int(round(bat.percent)), bool(bat.power_plugged))
        except Exception:
            return (None, None)

    def _check_once(self) -> Optional[MonitorState]:
        percent, plugged = self.read_battery()
        if percent is None or plugged is True:
            return None

        if percent <= self.config.battery_error_percent:
            return MonitorState(
                level=HealthLevel.ERROR,
                short_label=f"Bat: {percent}%!",
                detail=f"Critical battery ({percent}%) — plug in charger now!",
            )

        if percent <= self.config.battery_warn_percent:
            return MonitorState(
                level=HealthLevel.WARN,
                short_label=f"Bat: {percent}%",
                detail=f"Low battery ({percent}%) — consider plugging in charger",
            )

        return None

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                state = self._check_once()
                self.on_update(state)
            except Exception:
                pass
            self._stop_event.wait(self.config.battery_check_interval_sec)
