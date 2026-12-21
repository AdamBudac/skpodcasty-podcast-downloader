#!/usr/bin/env python3
"""
Build skript pre vytvorenie samostatného (onefile) spustiteľného súboru cez PyInstaller.

Dočasné build súbory a .spec uloží do `build/` a výsledný `.exe` do `dist/`.

Použitie:
    python tools/build_exe.py
    python tools/build_exe.py --console
    python tools/build_exe.py --name vlastny-nazov
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENTRY_SCRIPT = PROJECT_ROOT / "src" / "main.py"
BUILD_DIR = PROJECT_ROOT / "build"
DIST_DIR = PROJECT_ROOT / "dist"


def build_executable(
    app_name: str = "skpodcasty-podcast-downloader",
    console: bool = False,
    clean: bool = True,
) -> Path:
    """Spustí PyInstaller a vytvorí onefile exe v dist/."""
    if not ENTRY_SCRIPT.is_file():
        raise FileNotFoundError(f"Vstupný skript nebol nájdený: {ENTRY_SCRIPT}")

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    DIST_DIR.mkdir(parents=True, exist_ok=True)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--noconfirm",
        "--name",
        app_name,
        "--paths",
        str(PROJECT_ROOT),
        "--workpath",
        str(BUILD_DIR),
        "--specpath",
        str(BUILD_DIR),
        "--distpath",
        str(DIST_DIR),
        "--hidden-import",
        "tkinter",
        "--hidden-import",
        "tkinter.ttk",
        "--hidden-import",
        "tkinter.filedialog",
        "--hidden-import",
        "tkinter.messagebox",
        "--hidden-import",
        "tkinter.font",
    ]

    if clean:
        cmd.append("--clean")

    if console:
        cmd.append("--console")
    else:
        cmd.append("--windowed")

    cmd.append(str(ENTRY_SCRIPT))

    print("Spúšťam PyInstaller build...")
    print("Príkaz:", " ".join(cmd))
    subprocess.run(cmd, cwd=str(PROJECT_ROOT), check=True)

    ext = ".exe" if sys.platform == "win32" else ""
    output_path = DIST_DIR / f"{app_name}{ext}"
    if not output_path.is_file():
        raise RuntimeError(f"Build skončil bez chyby, ale výstupný súbor chýba: {output_path}")

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"✓ Build úspešne dokončený: {output_path} ({size_mb:.2f} MB)")
    return output_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build SKPodcasty Downloader ako onefile spustiteľný súbor (PyInstaller)."
    )
    parser.add_argument(
        "--name",
        default="skpodcasty-podcast-downloader",
        help="Názov výsledného súboru bez prípony (predvolene: skpodcasty-podcast-downloader)",
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="Ponechať konzolové okno (užitočné pre ladenie alebo CLI použitie na Windows)",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="Nevymazávať PyInstaller cache pred buildom",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        build_executable(
            app_name=args.name,
            console=args.console,
            clean=not args.no_clean,
        )
        return 0
    except subprocess.CalledProcessError as exc:
        print(f"Chyba: PyInstaller zlyhal s kódom {exc.returncode}.", file=sys.stderr)
        return exc.returncode or 1
    except Exception as exc:
        print(f"Chyba pri builde: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
