import faulthandler
import os
from pathlib import Path
import sys
import traceback

from src.alerts import AlertPlayer
from src.config import AppConfig
from src.monitors.audio_monitor import AudioMonitor
from src.monitors.battery_monitor import BatteryMonitor
from src.monitors.call_monitor import CallMonitor
from src.monitors.network_monitor import NetworkMonitor
from src.monitors.screen_monitor import ScreenShareMonitor
from src.ui.overlay import OverlayHUD
from src.ui.precheck import PreClassCheckWindow


def _setup_crash_logging():
    log_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ClassGuard"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = open(log_dir / "crash.log", "a", encoding="utf-8")
        faulthandler.enable(file=log_file, all_threads=True)
        return log_file
    except Exception:
        return None


def main() -> int:
    log_file = _setup_crash_logging()
    try:
        config = AppConfig()

        # Run pre-class diagnostic check window before launching HUD
        precheck = PreClassCheckWindow(config=config)
        if not precheck.run():
            return 0

        alert_player = AlertPlayer(
            cooldown_sec=config.alert_cooldown_sec,
            enabled=config.alert_sound_enabled,
        )

        hud = OverlayHUD(
            config=config,
            alert_player=alert_player,
            on_screen_click=lambda: screen_monitor.toggle_or_reset(),
        )

        net_monitor = NetworkMonitor(
            config, lambda state: hud.push_update("network", state)
        )
        audio_monitor = AudioMonitor(
            config, lambda state: hud.push_update("audio", state)
        )
        battery_monitor = BatteryMonitor(
            config, lambda state: hud.push_update("battery", state)
        )
        call_monitor = CallMonitor(config, lambda _state: None)
        screen_monitor = ScreenShareMonitor(
            config, call_monitor, lambda state: hud.push_update("screen", state)
        )

        net_monitor.start()
        audio_monitor.start()
        battery_monitor.start()
        call_monitor.start()
        screen_monitor.start()

        try:
            hud.run()
        finally:
            net_monitor.stop()
            audio_monitor.stop()
            battery_monitor.stop()
            call_monitor.stop()
            screen_monitor.stop()

        return 0
    except Exception:
        if log_file is not None:
            traceback.print_exc(file=log_file)
            log_file.flush()
        return 1
    finally:
        if log_file is not None:
            try:
                log_file.close()
            except Exception:
                pass


if __name__ == "__main__":
    sys.exit(main())
