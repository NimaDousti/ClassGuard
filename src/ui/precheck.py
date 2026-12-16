from pathlib import Path
import socket
import sys
import threading
import time
import tkinter as tk
from typing import Optional

from src.config import AppConfig
from src.monitors import HealthLevel
from src.monitors.battery_monitor import BatteryMonitor
from src.monitors.network_monitor import read_wifi_signal_percent

try:
    import sounddevice as sd
except Exception:
    sd = None

try:
    import comtypes
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
except Exception:
    comtypes = None
    AudioUtilities = None
    IAudioEndpointVolume = None

STATUS_STYLE = {
    HealthLevel.OK: ("✓", "#22c55e"),
    HealthLevel.WARN: ("!", "#f59e0b"),
    HealthLevel.ERROR: ("✕", "#ef4444"),
    HealthLevel.INFO: ("•", "#94a3b8"),
}


class PreClassCheckWindow:
    """Fast 3-second pre-class readiness check shown on launch."""

    def __init__(self, config: AppConfig):
        self.config = config
        self._cancelled = False
        self._auto_close_job: Optional[str] = None
        self._results: dict[str, tuple[HealthLevel, str]] = {}

        self.root = tk.Tk()
        self.root.title("ClassGuard — Pre-Class Check")
        self.root.geometry("380x270")
        self.root.resizable(False, False)
        self.root.configure(bg="#0f172a")
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self._on_cancel)

        try:
            base = Path(
                getattr(
                    sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent
                )
            )
            ico = base / "assets" / "classguard.ico"
            if ico.exists():
                self.root.iconbitmap(str(ico))
        except Exception:
            pass

        self._rows: dict[str, tuple[tk.Label, tk.Label]] = {}
        self._build_ui()
        self._center_window()

    def _center_window(self) -> None:
        self.root.update_idletasks()
        w, h = 380, 270
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg="#1e293b", padx=18, pady=12)
        header.pack(fill="x")

        tk.Label(
            header,
            text="Pre-Class System Check",
            fg="#f8fafc",
            bg="#1e293b",
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            header,
            text="Verifying Internet, Wi-Fi, Microphone & Battery...",
            fg="#94a3b8",
            bg="#1e293b",
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        body = tk.Frame(self.root, bg="#0f172a", padx=20, pady=12)
        body.pack(fill="both", expand=True)

        for key, title in (
            ("internet", "Internet"),
            ("wifi", "Wi-Fi Signal"),
            ("mic", "Microphone"),
            ("battery", "Battery"),
        ):
            row = tk.Frame(body, bg="#1e293b", padx=10, pady=6)
            row.pack(fill="x", pady=3)

            icon_lbl = tk.Label(
                row,
                text="•",
                fg="#94a3b8",
                bg="#1e293b",
                font=("Segoe UI", 10, "bold"),
                width=2,
            )
            icon_lbl.pack(side="left")

            title_lbl = tk.Label(
                row,
                text=title,
                fg="#e2e8f0",
                bg="#1e293b",
                font=("Segoe UI", 9, "bold"),
                width=12,
                anchor="w",
            )
            title_lbl.pack(side="left")

            val_lbl = tk.Label(
                row,
                text="Checking...",
                fg="#94a3b8",
                bg="#1e293b",
                font=("Segoe UI", 9),
                anchor="e",
            )
            val_lbl.pack(side="right", fill="x", expand=True)

            self._rows[key] = (icon_lbl, val_lbl)

        footer = tk.Frame(self.root, bg="#0f172a", padx=20, pady=10)
        footer.pack(fill="x")

        self.summary_lbl = tk.Label(
            footer,
            text="Running quick check...",
            fg="#94a3b8",
            bg="#0f172a",
            font=("Segoe UI", 9, "bold"),
        )
        self.summary_lbl.pack(side="left")

        self.start_btn = tk.Button(
            footer,
            text="Start HUD",
            command=self._on_continue,
            bg="#22c55e",
            fg="#052e16",
            activebackground="#16a34a",
            activeforeground="#ffffff",
            relief="flat",
            font=("Segoe UI", 9, "bold"),
            padx=14,
            pady=4,
            cursor="hand2",
        )
        self.start_btn.pack(side="right")

    def _update_row(self, key: str, level: HealthLevel, text: str) -> None:
        self._results[key] = (level, text)
        sym, color = STATUS_STYLE.get(level, ("•", "#94a3b8"))
        icon_lbl, val_lbl = self._rows[key]
        icon_lbl.config(text=sym, fg=color)
        val_lbl.config(text=text, fg=color if level != HealthLevel.INFO else "#cbd5e1")

    def _run_checks_worker(self) -> None:
        # 1. Internet connectivity & latency
        net_level, net_text = HealthLevel.ERROR, "Offline"
        for host, port in self.config.network_targets:
            t0 = time.perf_counter()
            try:
                with socket.create_connection((host, port), timeout=1.8):
                    ms = int(round((time.perf_counter() - t0) * 1000.0))
                    if ms >= self.config.latency_warn_ms:
                        net_level, net_text = HealthLevel.WARN, f"High Ping ({ms}ms)"
                    else:
                        net_level, net_text = HealthLevel.OK, f"Connected ({ms}ms)"
                    break
            except OSError:
                continue
        self.root.after(0, lambda: self._update_row("internet", net_level, net_text))

        # 2. Wi-Fi signal strength
        wifi_pct = read_wifi_signal_percent()
        if wifi_pct is None:
            wifi_level, wifi_text = HealthLevel.OK, "Wired / N/A"
        elif wifi_pct <= self.config.wifi_error_percent:
            wifi_level, wifi_text = HealthLevel.ERROR, f"Very Weak ({wifi_pct}%)"
        elif wifi_pct <= self.config.wifi_warn_percent:
            wifi_level, wifi_text = HealthLevel.WARN, f"Weak ({wifi_pct}%)"
        else:
            wifi_level, wifi_text = HealthLevel.OK, f"Strong ({wifi_pct}%)"
        self.root.after(0, lambda: self._update_row("wifi", wifi_level, wifi_text))

        # 3. Microphone device & Windows mute check
        mic_level, mic_text = HealthLevel.OK, "Ready"
        if sd is None:
            mic_level, mic_text = HealthLevel.ERROR, "Audio lib missing"
        else:
            try:
                info = sd.query_devices(kind="input")
                if not info:
                    mic_level, mic_text = HealthLevel.ERROR, "Not found"
            except Exception:
                mic_level, mic_text = HealthLevel.ERROR, "Not available"

        if (
            mic_level == HealthLevel.OK
            and AudioUtilities is not None
            and IAudioEndpointVolume is not None
        ):
            import ctypes

            ole32 = ctypes.windll.ole32
            com_inited = False
            enumerator = device = interface = volume = None
            try:
                hr = ole32.CoInitializeEx(None, 0)
                com_inited = hr in (0, 1)
                enumerator = AudioUtilities.GetDeviceEnumerator()
                device = enumerator.GetDefaultAudioEndpoint(1, 1)
                interface = device.Activate(
                    IAudioEndpointVolume._iid_, CLSCTX_ALL, None
                )
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                if bool(volume.GetMute()):
                    mic_level, mic_text = HealthLevel.ERROR, "Muted in Windows!"
            except Exception:
                pass
            finally:
                volume = interface = device = enumerator = None
                if com_inited:
                    try:
                        ole32.CoUninitialize()
                    except Exception:
                        pass
        self.root.after(0, lambda: self._update_row("mic", mic_level, mic_text))

        # 4. Battery status
        pct, plugged = BatteryMonitor.read_battery()
        if pct is None:
            bat_level, bat_text = HealthLevel.OK, "AC Power (Desktop)"
        elif plugged:
            bat_level, bat_text = HealthLevel.OK, f"{pct}% (Charging)"
        elif pct <= self.config.battery_error_percent:
            bat_level, bat_text = HealthLevel.ERROR, f"Critical ({pct}%)"
        elif pct <= self.config.battery_warn_percent:
            bat_level, bat_text = HealthLevel.WARN, f"Low ({pct}%)"
        else:
            bat_level, bat_text = HealthLevel.OK, f"{pct}% (OK)"
        self.root.after(0, lambda: self._update_row("battery", bat_level, bat_text))

        self.root.after(0, self._finalize)

    def _finalize(self) -> None:
        levels = [lvl for lvl, _ in self._results.values()]
        if HealthLevel.ERROR in levels:
            self.summary_lbl.config(
                text="Issue detected — please check!", fg="#ef4444"
            )
        elif HealthLevel.WARN in levels:
            self.summary_lbl.config(
                text="Ready (check warning above)", fg="#f59e0b"
            )
        else:
            self.summary_lbl.config(
                text="All Good — Starting HUD...", fg="#22c55e"
            )
            self._auto_close_job = self.root.after(2200, self._on_continue)

    def _on_continue(self) -> None:
        if self._auto_close_job is not None:
            try:
                self.root.after_cancel(self._auto_close_job)
            except Exception:
                pass
        self.root.destroy()

    def _on_cancel(self) -> None:
        self._cancelled = True
        self._on_continue()

    def run(self) -> bool:
        """Runs the pre-class check. Returns True to continue to HUD, False if closed."""
        threading.Thread(target=self._run_checks_worker, daemon=True).start()
        self.root.mainloop()
        return not self._cancelled
