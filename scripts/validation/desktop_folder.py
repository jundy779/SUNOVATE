"""Lokasi Desktop pengguna untuk laporan dan berkas demo.

Di banyak laptop Windows, Desktop dialihkan ke OneDrive
(misalnya C:\\Users\\nama\\OneDrive\\Desktop), sehingga ~/Desktop tidak ada. Urutan pencarian:

1. Windows: lokasi Desktop yang tercatat di Explorer (registri "User Shell Folders"), yang ikut
   berubah saat Desktop dialihkan ke OneDrive atau ke drive lain.
2. ~/Desktop.
3. Desktop di dalam folder OneDrive (variabel lingkungan OneDrive, OneDriveCommercial,
   OneDriveConsumer).

Bila tidak satu pun ada, hasilnya None dan pemanggil memakai folder kerja.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _windows_desktop() -> Path | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as key:
            value, _ = winreg.QueryValueEx(key, "Desktop")
    except OSError:
        return None
    return Path(os.path.expandvars(str(value)))


def desktop_dir() -> Path | None:
    candidates = [_windows_desktop(), Path.home() / "Desktop"]
    for name in ("OneDrive", "OneDriveCommercial", "OneDriveConsumer"):
        root = os.environ.get(name)
        if root:
            candidates.append(Path(root) / "Desktop")
    for candidate in candidates:
        if candidate is not None and candidate.is_dir():
            return candidate
    return None


def output_dir(keluaran: str) -> Path:
    """Folder hasil: --keluaran bila diisi (relatif dari INIT_CWD) atau Desktop."""
    start = Path(os.environ.get("INIT_CWD", Path.cwd()))
    if keluaran:
        folder = Path(keluaran)
        return folder if folder.is_absolute() else start / folder
    return desktop_dir() or start
