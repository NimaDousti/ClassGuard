"""Build standalone ClassGuard.exe and ClassGuard_Setup.exe using PyInstaller."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ICON = ROOT / "assets" / "classguard.ico"
VERSION_FILE = ROOT / "installer" / "version_info.txt"


def run_pyinstaller(args: list[str]) -> None:
    cmd = [sys.executable, "-m", "PyInstaller", *args]
    print("Running:", " ".join(str(x) for x in cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main() -> None:
    # 1. Build standalone portable executable: dist/ClassGuard.exe
    run_pyinstaller(
        [
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            "--name",
            "ClassGuard",
            "--icon",
            str(ICON),
            "--version-file",
            str(VERSION_FILE),
            "--add-data",
            f"{ROOT / 'assets'};assets",
            str(ROOT / "main.py"),
        ]
    )

    built_exe = ROOT / "dist" / "ClassGuard.exe"
    if not built_exe.exists():
        raise FileNotFoundError(f"Expected built executable at {built_exe}")

    # 2. Build GUI Setup installer: dist/ClassGuard_Setup.exe
    run_pyinstaller(
        [
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            "--name",
            "ClassGuard_Setup",
            "--icon",
            str(ICON),
            "--version-file",
            str(VERSION_FILE),
            "--add-data",
            f"{built_exe};.",
            "--add-data",
            f"{ROOT / 'assets'};assets",
            str(ROOT / "installer" / "setup_gui.py"),
        ]
    )

    print("\nBuild complete!")
    print(f"  Portable EXE : {built_exe}")
    print(f"  Setup EXE    : {ROOT / 'dist' / 'ClassGuard_Setup.exe'}")


if __name__ == "__main__":
    main()
