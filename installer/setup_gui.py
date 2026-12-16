import ctypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox
import winreg

APP_NAME = "ClassGuard"
APP_VERSION = "1.0.0"
PUBLISHER = "NimaDousti"
INSTALL_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Programs" / APP_NAME
DESKTOP_DIR = Path.home() / "Desktop"
START_MENU_DIR = (
    Path(os.environ.get("APPDATA", Path.home()))
    / "Microsoft"
    / "Windows"
    / "Start Menu"
    / "Programs"
)

UNINSTALL_REG_KEY = f"Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_NAME}"
STARTUP_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def get_bundled_exe() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / f"{APP_NAME}.exe"
    return Path(__file__).resolve().parent.parent / "dist" / f"{APP_NAME}.exe"


def get_bundled_icon() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets" / "classguard.ico"
    return Path(__file__).resolve().parent.parent / "assets" / "classguard.ico"


def create_shortcut(
    target: Path, shortcut_path: Path, working_dir: Path, icon_path: Path
) -> None:
    ps_script = (
        f"$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{str(shortcut_path)}'); "
        f"$sc.TargetPath = '{str(target)}'; "
        f"$sc.WorkingDirectory = '{str(working_dir)}'; "
        f"$sc.IconLocation = '{str(icon_path)},0'; "
        f"$sc.Description = '{APP_NAME} - Online Class Monitor'; "
        f"$sc.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def create_uninstaller(install_dir: Path) -> Path:
    uninstall_bat = install_dir / "Uninstall.bat"
    desktop_lnk = DESKTOP_DIR / f"{APP_NAME}.lnk"
    start_lnk = START_MENU_DIR / f"{APP_NAME}.lnk"
    content = (
        f"@echo off\n"
        f"taskkill /F /IM {APP_NAME}.exe >nul 2>&1\n"
        f'del /F /Q "{desktop_lnk}" >nul 2>&1\n'
        f'del /F /Q "{start_lnk}" >nul 2>&1\n'
        f'reg delete "HKCU\\{STARTUP_REG_KEY}" /v "{APP_NAME}" /f >nul 2>&1\n'
        f'reg delete "HKCU\\{UNINSTALL_REG_KEY}" /f >nul 2>&1\n'
        f'cd /d "%TEMP%"\n'
        f'rmdir /S /Q "{install_dir}" >nul 2>&1\n'
        f"echo {APP_NAME} has been uninstalled.\n"
    )
    uninstall_bat.write_text(content, encoding="utf-8")
    return uninstall_bat


def register_uninstaller(
    install_dir: Path, exe_path: Path, uninstall_bat: Path
) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(exe_path))
        winreg.SetValueEx(
            key, "UninstallString", 0, winreg.REG_SZ, f'cmd /c "{uninstall_bat}"'
        )
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


class SetupWizard:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} Setup")
        self.root.geometry("430x318")
        self.root.resizable(False, False)
        self.root.configure(bg="#0f172a")

        try:
            base = Path(
                getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent)
            )
            ico = base / "assets" / "classguard.ico"
            if ico.exists():
                self.root.iconbitmap(str(ico))
        except Exception:
            pass

        self.var_desktop = tk.BooleanVar(value=True)
        self.var_startmenu = tk.BooleanVar(value=True)
        self.var_startup = tk.BooleanVar(value=False)
        self.var_launch = tk.BooleanVar(value=True)

        self._build_ui()
        self._center_window()

    def _center_window(self) -> None:
        self.root.update_idletasks()
        w, h = 430, 318
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg="#1e293b", padx=20, pady=14)
        header.pack(fill="x")

        tk.Label(
            header,
            text=f"Install {APP_NAME} v{APP_VERSION}",
            fg="#f8fafc",
            bg="#1e293b",
            font=("Segoe UI", 14, "bold"),
            anchor="w",
        ).pack(fill="x")

        tk.Label(
            header,
            text="Always-on-Top Network, Mic & Screen Share Monitor",
            fg="#94a3b8",
            bg="#1e293b",
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        tk.Label(
            header,
            text=f"Developed by {PUBLISHER}",
            fg="#38bdf8",
            bg="#1e293b",
            font=("Segoe UI", 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(3, 0))

        body = tk.Frame(self.root, bg="#0f172a", padx=22, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(
            body,
            text=f"Install folder: {INSTALL_DIR}",
            fg="#cbd5e1",
            bg="#0f172a",
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(fill="x", pady=(0, 10))

        cb_style = dict(
            bg="#0f172a",
            fg="#e2e8f0",
            selectcolor="#1e293b",
            activebackground="#0f172a",
            activeforeground="#ffffff",
            font=("Segoe UI", 9),
            anchor="w",
        )

        tk.Checkbutton(
            body, text="Create Desktop shortcut", variable=self.var_desktop, **cb_style
        ).pack(fill="x", pady=2)

        tk.Checkbutton(
            body,
            text="Create Start Menu shortcut",
            variable=self.var_startmenu,
            **cb_style,
        ).pack(fill="x", pady=2)

        tk.Checkbutton(
            body,
            text="Start automatically with Windows",
            variable=self.var_startup,
            **cb_style,
        ).pack(fill="x", pady=2)

        tk.Checkbutton(
            body,
            text=f"Launch {APP_NAME} after installation",
            variable=self.var_launch,
            **cb_style,
        ).pack(fill="x", pady=2)

        footer = tk.Frame(self.root, bg="#0f172a", padx=22, pady=12)
        footer.pack(fill="x")

        self.status_lbl = tk.Label(
            footer,
            text="",
            fg="#38bdf8",
            bg="#0f172a",
            font=("Segoe UI", 9),
        )
        self.status_lbl.pack(side="left")

        self.install_btn = tk.Button(
            footer,
            text="Install",
            command=self._do_install,
            bg="#22c55e",
            fg="#052e16",
            activebackground="#16a34a",
            activeforeground="#ffffff",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=18,
            pady=5,
            cursor="hand2",
        )
        self.install_btn.pack(side="right")

    def _do_install(self) -> None:
        src_exe = get_bundled_exe()
        if not src_exe.exists():
            messagebox.showerror(
                "Error", f"Bundled executable not found:\n{src_exe}"
            )
            return

        self.install_btn.config(state="disabled")
        self.status_lbl.config(text="Installing...")
        self.root.update()

        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", f"{APP_NAME}.exe"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )

            INSTALL_DIR.mkdir(parents=True, exist_ok=True)
            dst_exe = INSTALL_DIR / f"{APP_NAME}.exe"
            shutil.copy2(src_exe, dst_exe)

            src_ico = get_bundled_icon()
            dst_ico = INSTALL_DIR / "classguard_v2.ico"
            if src_ico.exists():
                shutil.copy2(src_ico, dst_ico)
            icon_for_shortcut = dst_ico if dst_ico.exists() else dst_exe

            uninstall_bat = create_uninstaller(INSTALL_DIR)
            register_uninstaller(INSTALL_DIR, icon_for_shortcut, uninstall_bat)

            if self.var_desktop.get() and DESKTOP_DIR.exists():
                create_shortcut(
                    dst_exe,
                    DESKTOP_DIR / f"{APP_NAME}.lnk",
                    INSTALL_DIR,
                    icon_for_shortcut,
                )

            if self.var_startmenu.get() and START_MENU_DIR.exists():
                create_shortcut(
                    dst_exe,
                    START_MENU_DIR / f"{APP_NAME}.lnk",
                    INSTALL_DIR,
                    icon_for_shortcut,
                )

            try:
                ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
            except Exception:
                pass

            if self.var_startup.get():
                with winreg.CreateKey(
                    winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY
                ) as key:
                    winreg.SetValueEx(
                        key, APP_NAME, 0, winreg.REG_SZ, f'"{dst_exe}"'
                    )
            else:
                try:
                    with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER,
                        STARTUP_REG_KEY,
                        0,
                        winreg.KEY_SET_VALUE,
                    ) as key:
                        winreg.DeleteValue(key, APP_NAME)
                except OSError:
                    pass

            if self.var_launch.get():
                subprocess.Popen([str(dst_exe)], cwd=str(INSTALL_DIR))

            self.status_lbl.config(text="Installed!", fg="#22c55e")
            messagebox.showinfo(
                "Installation Complete",
                f"{APP_NAME} has been installed successfully!\n\nLocation: {INSTALL_DIR}",
            )
            self.root.destroy()
        except Exception as exc:
            self.install_btn.config(state="normal")
            self.status_lbl.config(text="Failed", fg="#ef4444")
            messagebox.showerror("Installation Failed", str(exc))

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    SetupWizard().run()
