import threading
import time
import winsound


class AlertPlayer:
    """Plays short, non-intrusive audio cues with cooldown."""

    def __init__(self, cooldown_sec: float = 12.0, enabled: bool = True):
        self.cooldown_sec = cooldown_sec
        self.enabled = enabled
        self._last_played = {}
        self._lock = threading.Lock()

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled

    def play(self, key: str, severity: str = "error") -> None:
        if not self.enabled:
            return
        now = time.monotonic()
        with self._lock:
            last = self._last_played.get(key, 0.0)
            if now - last < self.cooldown_sec:
                return
            self._last_played[key] = now

        threading.Thread(
            target=self._beep_sequence,
            args=(severity,),
            daemon=True,
        ).start()

    @staticmethod
    def _beep_sequence(severity: str) -> None:
        try:
            if severity == "error":
                winsound.Beep(880, 140)
                time.sleep(0.06)
                winsound.Beep(660, 180)
            else:
                winsound.Beep(740, 120)
        except RuntimeError:
            try:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                pass
