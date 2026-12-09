"""Uygulamanın masaüstü kimliği (Wayland/GNOME).

xdg-desktop-portal, Flatpak dışı uygulamaların kimliğini çalıştıkları systemd
biriminden tahmin eder; bu kimlik uygulamanın nasıl başlatıldığına göre değişir
(terminal, GNOME kısayolu...). Ekran görüntüsü izni kimliğe bağlı olduğundan sabit bir
kimlik kullanıyoruz:
  * ~/.local/share/applications/<APP_ID>.desktop  (portal kimliği bu dosyayla doğrular)
  * wayland_capture her istekten önce org.freedesktop.host.portal.Registry.Register
  * --install-gnome-shortcut, izin deposuna bu kimlik için ekran görüntüsü iznini yazar.
    GNOME izin penceresini yalnızca odaktaki uygulamaya gösterdiği için, tepside
    penceresiz çalışan bu uygulama izni kendisi isteyemez.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Callable

APP_ID = "io.github.denizstyy.EkranOCR"
APP_NAME = "Ekran OCR"

PERMISSION_TABLE = "screenshot"
PERMISSION_ID = "screenshot"

StoreCall = Callable[[str, tuple], None]

_SIGNATURES = {"SetPermission": "(sbssas)", "DeletePermission": "(sss)"}


class PermissionNotFound(Exception):
    pass


def applications_dir() -> Path:
    data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(data) / "applications"


def _exec_quote(arg: str) -> str:
    """Desktop Entry Exec alanı için tırnaklama (spesifikasyondaki ayrılmış karakterler)."""
    if arg and not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg
    escaped = "".join("\\" + c if c in '"`$\\' else c for c in arg)
    return f'"{escaped}"'


def desktop_entry(python: str | None = None, script: str | None = None) -> str:
    script = script or str(Path(__file__).resolve().with_name("main.py"))
    exec_line = " ".join(_exec_quote(a) for a in (python or sys.executable, script))
    # Keyfile biçiminde ters bölü kaçışı ikiye katlanır
    exec_line = exec_line.replace("\\", "\\\\")
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        "Comment=Ekrandan metin okuyup panoya kopyalar (OCR)\n"
        f"Exec={exec_line}\n"
        "Icon=accessories-screenshot\n"
        "Terminal=false\n"
        "Categories=Utility;\n"
    )


def install_desktop_file(directory: Path | None = None) -> Path:
    directory = directory or applications_dir()
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{APP_ID}.desktop"
    path.write_text(desktop_entry(), encoding="utf-8")
    return path


def remove_desktop_file(directory: Path | None = None) -> None:
    (directory or applications_dir()).joinpath(f"{APP_ID}.desktop").unlink(missing_ok=True)


def _store_call(method: str, args: tuple) -> None:
    """org.freedesktop.impl.portal.PermissionStore yöntemini çağırır."""
    import gi

    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib

    conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    try:
        conn.call_sync(
            "org.freedesktop.impl.portal.PermissionStore",
            "/org/freedesktop/impl/portal/PermissionStore",
            "org.freedesktop.impl.portal.PermissionStore",
            method, GLib.Variant(_SIGNATURES[method], args), None,
            Gio.DBusCallFlags.NONE, -1, None,
        )
    except GLib.Error as exc:
        if "NotFound" in (Gio.DBusError.get_remote_error(exc) or ""):
            raise PermissionNotFound() from exc
        raise


def grant_screenshot_permission(call: StoreCall = _store_call) -> None:
    call("SetPermission", (PERMISSION_TABLE, True, PERMISSION_ID, APP_ID, ["yes"]))


def revoke_screenshot_permission(call: StoreCall = _store_call) -> None:
    try:
        call("DeletePermission", (PERMISSION_TABLE, PERMISSION_ID, APP_ID))
    except PermissionNotFound:
        pass
