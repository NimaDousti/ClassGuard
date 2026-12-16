import ctypes
from pathlib import Path
import queue
import sys
import tkinter as tk
from typing import Callable, Optional

from src.alerts import AlertPlayer
from src.config import AppConfig
from src.monitors import HealthLevel, MonitorState

GWL_EXSTYLE = -20
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

user32 = ctypes.windll.user32

LEVEL_COLORS = {
    HealthLevel.OK: "#22c55e",
    HealthLevel.WARN: "#f59e0b",
    HealthLevel.ERROR: "#ef4444",
    HealthLevel.INFO: "#94a3b8",
}


class StatusPill(tk.Frame):
    """Single compact indicator pill (colored dot + short English label)."""

    def __init__(
        self,
        master: tk.Widget,
        initial_text: str,
        on_click: Optional[Callable[[], None]] = None,
    ):
        super().__init__(master, bg="#1e293b", padx=8, pady=4)
        self._on_click = on_click

        self.dot_canvas = tk.Canvas(
            self, width=10, height=10, bg="#1e293b", highlightthickness=0
        )
        self.dot_id = self.dot_canvas.create_oval(
            1, 1, 9, 9, fill="#94a3b8", outline=""
        )

        self.label = tk.Label(
            self,
            text=initial_text,
            fg="#f8fafc",
            bg="#1e293b",
            font=("Segoe UI", 9, "bold"),
        )

        self.dot_canvas.pack(side="left", padx=(0, 6))
        self.label.pack(side="left")

        if on_click is not None:
            for w in (self, self.dot_canvas, self.label):
                w.config(cursor="hand2")
                w.bind("<Button-1>", self._handle_click)

    def _handle_click(self, _event) -> str:
        if self._on_click:
            self._on_click()
        return "break"

    def update_state(self, state: MonitorState) -> None:
        color = LEVEL_COLORS.get(state.level, "#94a3b8")
        self.dot_canvas.itemconfig(self.dot_id, fill=color)
        self.label.config(text=state.short_label)


class OverlayHUD:
    """Lightweight, draggable, Always-on-Top English HUD above PowerPoint Fullscreen."""

    def __init__(
        self,
        config: AppConfig,
        alert_player: AlertPlayer,
        on_screen_click: Optional[Callable[[], None]] = None,
    ):
        self.config = config
        self.alert_player = alert_player
        self._on_screen_click = on_screen_click

        self._queue: queue.Queue = queue.Queue()
        self._states: dict[str, MonitorState] = {}
        self._battery_visible = False
        self._blink_on = False
        self._drag_x = 0
        self._drag_y = 0

        self.root = tk.Tk()
        self._setup_window()
        self._build_ui()
        self._bind_drag(self.container)
        self._position_top_right()

    def _setup_window(self) -> None:
        self.root.title("ClassGuard")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-alpha", self.config.overlay_opacity)
        self.root.configure(bg="#0f172a")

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

    def _build_ui(self) -> None:
        self.border_frame = tk.Frame(self.root, bg="#475569", padx=2, pady=2)
        self.border_frame.pack(fill="both", expand=True)

        self.container = tk.Frame(self.border_frame, bg="#0f172a", padx=8, pady=6)
        self.container.pack(fill="both", expand=True)

        self.net_pill = StatusPill(self.container, "Net: ...")
        self.audio_pill = StatusPill(self.container, "Mic: ...")
        self.screen_pill = StatusPill(
            self.container, "Screen: OFF", on_click=self._on_screen_click
        )
        self.battery_pill = StatusPill(self.container, "Bat: ...")

        self.mute_btn = tk.Button(
            self.container,
            text="🔔",
            command=self._toggle_alert_sound,
            bg="#0f172a",
            fg="#e2e8f0",
            activebackground="#334155",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            font=("Segoe UI Emoji", 10),
            cursor="hand2",
            padx=4,
        )

        self.close_btn = tk.Button(
            self.container,
            text="✕",
            command=self.close,
            bg="#0f172a",
            fg="#94a3b8",
            activebackground="#7f1d1d",
            activeforeground="#ffffff",
            relief="flat",
            bd=0,
            font=("Segoe UI", 10, "bold"),
            cursor="hand2",
            padx=4,
        )

        self.net_pill.pack(side="left", padx=3)
        self.audio_pill.pack(side="left", padx=3)
        self.screen_pill.pack(side="left", padx=3)
        self.mute_btn.pack(side="left", padx=(6, 2))
        self.close_btn.pack(side="left", padx=(2, 0))

        self._pills = {
            "network": self.net_pill,
            "audio": self.audio_pill,
            "screen": self.screen_pill,
            "battery": self.battery_pill,
        }

    def _bind_drag(self, widget: tk.Widget) -> None:
        if isinstance(widget, tk.Button):
            return
        if isinstance(widget, StatusPill) and widget._on_click is not None:
            return
        widget.bind("<ButtonPress-1>", self._start_drag)
        widget.bind("<B1-Motion>", self._on_drag)
        for child in widget.winfo_children():
            self._bind_drag(child)

    def _start_drag(self, event) -> None:
        self._drag_x = event.x_root - self.root.winfo_x()
        self._drag_y = event.y_root - self.root.winfo_y()

    def _on_drag(self, event) -> None:
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def _position_top_right(self) -> None:
        self.root.update_idletasks()
        w = self.root.winfo_reqwidth()
        screen_w = self.root.winfo_screenwidth()
        x = max(10, screen_w - w - 20)
        y = 16
        self.root.geometry(f"+{x}+{y}")

    def _apply_win32_exstyle(self) -> None:
        hwnd = self.root.winfo_id()
        parent = user32.GetParent(hwnd)
        target_hwnd = parent if parent else hwnd
        ex_style = user32.GetWindowLongW(target_hwnd, GWL_EXSTYLE)
        ex_style |= WS_EX_TOPMOST | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
        user32.SetWindowLongW(target_hwnd, GWL_EXSTYLE, ex_style)

    def _enforce_topmost(self) -> None:
        try:
            hwnd = self.root.winfo_id()
            parent = user32.GetParent(hwnd)
            target_hwnd = parent if parent else hwnd
            user32.SetWindowPos(
                target_hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
            )
        except Exception:
            pass
        self.root.after(self.config.topmost_refresh_ms, self._enforce_topmost)

    def push_update(self, key: str, state: Optional[MonitorState]) -> None:
        """Thread-safe method called by background monitors."""
        self._queue.put((key, state))

    def _poll_updates(self) -> None:
        updated = False
        while True:
            try:
                key, state = self._queue.get_nowait()
            except queue.Empty:
                break
            self._handle_state(key, state)
            updated = True

        if updated:
            self.root.update_idletasks()
        self.root.after(150, self._poll_updates)

    def _overall_level(self) -> HealthLevel:
        levels = [s.level for s in self._states.values()]
        if HealthLevel.ERROR in levels:
            return HealthLevel.ERROR
        if HealthLevel.WARN in levels:
            return HealthLevel.WARN
        return HealthLevel.OK

    def _apply_border_style(self, overall: HealthLevel, blink: bool = False) -> None:
        if overall == HealthLevel.ERROR:
            border_color = "#fca5a5" if blink else "#ef4444"
            bg_color = "#7f1d1d" if blink else "#450a0a"
        elif overall == HealthLevel.WARN:
            border_color = "#f59e0b"
            bg_color = "#1c1917"
        else:
            border_color = "#475569"
            bg_color = "#0f172a"

        self.border_frame.config(bg=border_color)
        self.container.config(bg=bg_color)
        self.mute_btn.config(bg=bg_color)
        self.close_btn.config(bg=bg_color)

    def _handle_state(self, key: str, state: Optional[MonitorState]) -> None:
        prev = self._states.get(key)

        if key == "battery":
            if state is None:
                self._states.pop("battery", None)
                if self._battery_visible:
                    self.battery_pill.pack_forget()
                    self._battery_visible = False
                self._apply_border_style(self._overall_level(), blink=False)
                return
            if not self._battery_visible:
                self.battery_pill.pack(side="left", padx=3, before=self.mute_btn)
                self._battery_visible = True

        if state is None:
            return

        self._states[key] = state
        pill = self._pills.get(key)
        if pill:
            pill.update_state(state)

        overall = self._overall_level()
        self._apply_border_style(overall, blink=False)

        if state.level == HealthLevel.ERROR and (
            prev is None or prev.level != HealthLevel.ERROR
        ):
            self.alert_player.play(key, severity="error")
        elif state.level == HealthLevel.WARN and (
            prev is None or prev.level not in (HealthLevel.WARN, HealthLevel.ERROR)
        ):
            self.alert_player.play(key, severity="warn")

    def _blink_tick(self) -> None:
        if self._overall_level() == HealthLevel.ERROR:
            self._blink_on = not self._blink_on
            self._apply_border_style(HealthLevel.ERROR, blink=self._blink_on)
        elif self._blink_on:
            self._blink_on = False
            self._apply_border_style(self._overall_level(), blink=False)
        self.root.after(600, self._blink_tick)

    def _toggle_alert_sound(self) -> None:
        new_state = not self.alert_player.enabled
        self.alert_player.set_enabled(new_state)
        self.mute_btn.config(text="🔔" if new_state else "🔕")

    def close(self) -> None:
        self.root.quit()
        self.root.destroy()

    def run(self) -> None:
        self.root.update()
        self._apply_win32_exstyle()
        self._enforce_topmost()
        self._poll_updates()
        self._blink_tick()
        self.root.mainloop()
