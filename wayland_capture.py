"""Wayland'de ekran görüntüsü: xdg-desktop-portal Screenshot arayüzü.

Wayland'de uygulamalar ekranı doğrudan okuyamaz (mss siyah görüntü verir). Portal,
masaüstünün (GNOME) kendisinden tam ekran görüntüsü ister; ilk kullanımda GNOME bir
kez izin sorabilir. Görüntü geçici bir PNG olarak döner, belleğe okunup dosya silinir.

D-Bus için apt'deki python3-gi (Gio) kullanılır; venv --system-site-packages ile
oluşturulmalıdır. Bu modül yalnızca Wayland'de, capture.py tarafından içe aktarılır.
"""

from __future__ import annotations

import io
import uuid
from pathlib import Path
from urllib.parse import unquote, urlparse

from PIL import Image

from app_identity import APP_ID
from capture import CaptureError, Region
from i18n import t

PORTAL_BUS = "org.freedesktop.portal.Desktop"
PORTAL_PATH = "/org/freedesktop/portal/desktop"


def _import_gi():
    try:
        import gi

        gi.require_version("Gio", "2.0")
        from gi.repository import Gio, GLib
    except (ImportError, ValueError) as exc:
        raise CaptureError(t("capture.no_gi")) from exc
    return Gio, GLib


def grab_screen_portal(timeout_s: float = 15.0) -> Image.Image:
    """Tüm masaüstünün görüntüsü (RGB). Hata/iptal/zaman aşımında CaptureError."""
    Gio, GLib = _import_gi()
    conn = _open_registered_connection(Gio, GLib)

    token = "ekranocr" + uuid.uuid4().hex
    sender = conn.get_unique_name()[1:].replace(".", "_")
    request_path = f"{PORTAL_PATH}/request/{sender}/{token}"
    result: dict = {}

    # Kendi bağlamımız: tepsi uygulamasının (pystray/GTK) ana döngüsüne karışmayalım
    ctx = GLib.MainContext()
    ctx.push_thread_default()
    try:
        def on_response(_conn, _sender, _path, _iface, _signal, params, _data=None):
            code, results = params.unpack()
            result["code"] = code
            result["results"] = results

        sub_id = conn.signal_subscribe(
            PORTAL_BUS, "org.freedesktop.portal.Request", "Response", request_path,
            None, Gio.DBusSignalFlags.NONE, on_response, None,
        )
        try:
            options = {
                "handle_token": GLib.Variant("s", token),
                "interactive": GLib.Variant("b", False),
            }
            conn.call_sync(
                PORTAL_BUS, PORTAL_PATH, "org.freedesktop.portal.Screenshot", "Screenshot",
                GLib.Variant("(sa{sv})", ("", options)), None, Gio.DBusCallFlags.NONE, -1, None,
            )

            timeout = GLib.timeout_source_new(int(timeout_s * 1000))
            timeout.set_callback(lambda *_: result.setdefault("timeout", True) and False)
            timeout.attach(ctx)
            try:
                while "code" not in result and "timeout" not in result:
                    ctx.iteration(True)
            finally:
                timeout.destroy()
        except GLib.Error as exc:
            raise CaptureError(t("capture.portal_failed", error=exc.message)) from exc
        finally:
            conn.signal_unsubscribe(sub_id)
    finally:
        ctx.pop_thread_default()
        conn.close_sync(None)

    if "code" not in result:
        raise CaptureError(t("capture.portal_timeout"))
    if result["code"] == 1:
        raise CaptureError(t("capture.portal_denied"))
    uri = result["results"].get("uri") if result["code"] == 0 else None
    if not uri:
        raise CaptureError(t("capture.portal_failed", error=f"response {result['code']}"))
    return _load_and_delete(uri)


def _open_registered_connection(Gio, GLib):
    """Özel bir oturum veri yolu bağlantısı açar ve uygulamayı sabit kimlikle tanıtır.

    Register, bağlantıdaki ilk portal çağrısı olmalı; paylaşılan bağlantıyı (pystray vb.)
    etkilememek için her yakalamada kısa ömürlü ayrı bir bağlantı kullanılır."""
    try:
        address = Gio.dbus_address_get_for_bus_sync(Gio.BusType.SESSION, None)
        conn = Gio.DBusConnection.new_for_address_sync(
            address,
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None, None,
        )
    except GLib.Error as exc:
        raise CaptureError(t("capture.portal_failed", error=exc.message)) from exc
    try:
        conn.call_sync(
            PORTAL_BUS, PORTAL_PATH, "org.freedesktop.host.portal.Registry", "Register",
            GLib.Variant("(sa{sv})", (APP_ID, {})), None, Gio.DBusCallFlags.NONE, -1, None,
        )
    except GLib.Error as exc:
        conn.close_sync(None)
        raise CaptureError(t("capture.not_set_up", error=exc.message)) from exc
    return conn


def _load_and_delete(uri: str) -> Image.Image:
    path = Path(unquote(urlparse(uri).path))
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise CaptureError(t("capture.portal_failed", error=exc)) from exc
    try:
        path.unlink()  # portal dosyayı bizim için yazdı; iz bırakmayalım
    except OSError:
        pass
    return Image.open(io.BytesIO(data)).convert("RGB")


def logical_screen() -> Region:
    """Seçim penceresinin (XWayland üzerinde tkinter) kapsayacağı mantıksal ekran."""
    import tkinter as tk

    root = tk.Tk()
    root.withdraw()
    try:
        return Region(0, 0, root.winfo_screenwidth(), root.winfo_screenheight())
    finally:
        root.destroy()
