"""GNOME özel klavye kısayolunu kurar/kaldırır (Wayland'de global kısayol yerine).

GNOME, özel kısayolları gsettings'te iki yerde tutar:
  * org.gnome.settings-daemon.plugins.media-keys custom-keybindings
      -> tüm özel kısayolların yol listesi (kullanıcının diğer kısayolları da burada)
  * org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:<yol>
      -> her kısayolun name / command / binding anahtarları

Bu modül yalnızca kendi yolunu (KEY_PATH) ekler/çıkarır; diğer kısayollara dokunmaz.
gsettings komutu `run` parametresiyle değiştirilebilir (testler sahte bir uygulama verir).
"""

from __future__ import annotations

import ast
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Callable

from hotkey import Combo

KEY_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ekran-ocr/"
SHORTCUT_NAME = "Ekran OCR"
LIST_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
LIST_KEY = "custom-keybindings"
ITEM_SCHEMA = f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{KEY_PATH}"

Runner = Callable[[list[str]], str]

_MOD_ORDER = [("ctrl", "<Control>"), ("alt", "<Alt>"), ("shift", "<Shift>"), ("win", "<Super>")]


def _run(args: list[str]) -> str:
    """gsettings'i çalıştırır; hata olursa CalledProcessError / FileNotFoundError."""
    return subprocess.run(args, check=True, capture_output=True, text=True).stdout


def combo_to_gnome_binding(combo: Combo) -> str:
    mods = "".join(tag for name, tag in _MOD_ORDER if name in combo.modifiers)
    key = combo.key.upper() if combo.is_function_key else combo.key.lower()
    return mods + key


def parse_path_list(text: str) -> list[str]:
    """gsettings çıktısı: "@as []", "[]" veya "['/a/', '/b/']"."""
    text = text.strip()
    if text.startswith("@as"):
        text = text[3:].strip()
    return list(ast.literal_eval(text)) if text else []


def _gv_str(value: str) -> str:
    """GVariant metin biçiminde tek tırnaklı string."""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def format_path_list(paths: list[str]) -> str:
    return "[" + ", ".join(_gv_str(p) for p in paths) + "]"


def trigger_command(python: str | None = None, script: str | None = None) -> str:
    script = script or str(Path(__file__).resolve().with_name("main.py"))
    return shlex.join([python or sys.executable, script, "--trigger"])


def _get_paths(run: Runner) -> list[str]:
    return parse_path_list(run(["gsettings", "get", LIST_SCHEMA, LIST_KEY]))


def _set_paths(paths: list[str], run: Runner) -> None:
    run(["gsettings", "set", LIST_SCHEMA, LIST_KEY, format_path_list(paths)])


def install(combo: Combo, run: Runner = _run, command: str | None = None) -> None:
    for key, value in (
        ("name", SHORTCUT_NAME),
        ("command", command or trigger_command()),
        ("binding", combo_to_gnome_binding(combo)),
    ):
        run(["gsettings", "set", ITEM_SCHEMA, key, _gv_str(value)])
    paths = _get_paths(run)
    if KEY_PATH not in paths:
        _set_paths(paths + [KEY_PATH], run)


def uninstall(run: Runner = _run) -> None:
    paths = _get_paths(run)
    if KEY_PATH in paths:
        _set_paths([p for p in paths if p != KEY_PATH], run)
    run(["gsettings", "reset-recursively", ITEM_SCHEMA])


def is_installed(run: Runner = _run) -> bool:
    return KEY_PATH in _get_paths(run)
