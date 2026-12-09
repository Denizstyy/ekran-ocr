"""Ekran Görüntüsü ve OCR Metin Çıkarıcı — giriş noktası.

Varsayılan: sistem tepsisinde arka planda çalışır (global kısayol + menü).
--once: tek seferlik çalıştırma (seç -> OCR -> panoya kopyala -> çık).
--ui-lang: arayüz dili (auto / tr / en). Varsayılan: sistem dili.

Örnekler:
    python main.py                        # tepsi modu, kısayol Ctrl+Shift+X
    python main.py --ui-lang en           # İngilizce arayüz
    python main.py --hotkey ctrl+alt+t    # farklı kısayol
    python main.py --once                 # tek seferlik
    python main.py --once --capture-only --show   # yalnızca yakala ve göster
    python main.py --once --debug-dir debug       # ham/ön işlenmiş görüntüleri kaydet
"""

from __future__ import annotations

import argparse
import sys
import time

import app_identity
import capture
import gnome_shortcut
import i18n
import pipeline
from i18n import t
from ocr import DEFAULT_LANG
from pipeline import CaptureError, OCRError, Settings
from trigger import send_trigger

UI_LANG_CHOICES = ("auto", *i18n.SUPPORTED)


def _preparse_ui_lang(argv: list[str] | None) -> str:
    """Yardım metni de doğru dilde çıksın diye --ui-lang'i asıl ayrıştırmadan önce okur."""
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--ui-lang", choices=UI_LANG_CHOICES, default="auto")
    known, _ = pre.parse_known_args(argv)
    return known.ui_lang


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    i18n.set_language(_preparse_ui_lang(argv))

    p = argparse.ArgumentParser(description=t("cli.description"))
    p.add_argument("--once", action="store_true", help=t("cli.once"))
    p.add_argument("--hotkey", default="ctrl+shift+x", help=t("cli.hotkey"))
    p.add_argument("--ui-lang", choices=UI_LANG_CHOICES, default="auto", help=t("cli.ui_lang"))
    p.add_argument("--trigger", action="store_true", help=t("cli.trigger"))
    p.add_argument("--install-gnome-shortcut", action="store_true", help=t("cli.install_gnome"))
    p.add_argument("--uninstall-gnome-shortcut", action="store_true", help=t("cli.uninstall_gnome"))

    g = p.add_argument_group(t("cli.group.capture"))
    g.add_argument("--live", action="store_true", help=t("cli.live"))
    g.add_argument("--delay", type=float, default=0.0, help=t("cli.delay"))
    g.add_argument("--save", metavar="FILE", help=t("cli.save"))
    g.add_argument("--show", action="store_true", help=t("cli.show"))
    g.add_argument("--capture-only", action="store_true", help=t("cli.capture_only"))

    o = p.add_argument_group(t("cli.group.ocr"))
    o.add_argument("--lang", default=DEFAULT_LANG, help=t("cli.lang", default=DEFAULT_LANG))
    o.add_argument("--psm", type=int, default=3, help=t("cli.psm"))
    o.add_argument("--scale", type=float, default=2.0, help=t("cli.scale"))
    o.add_argument("--no-invert", action="store_true", help=t("cli.no_invert"))
    o.add_argument("--keep-lines", action="store_true", help=t("cli.keep_lines"))
    o.add_argument("--debug-dir", metavar="DIR", help=t("cli.debug_dir"))

    out = p.add_argument_group(t("cli.group.output"))
    out.add_argument("--no-copy", action="store_true", help=t("cli.no_copy"))
    out.add_argument("--no-notify", action="store_true", help=t("cli.no_notify"))
    return p.parse_args(argv)


def settings_from_args(args: argparse.Namespace) -> Settings:
    return Settings(
        lang=args.lang, psm=args.psm, scale=args.scale, invert_dark=not args.no_invert,
        join_lines=not args.keep_lines, live=args.live, notify=not args.no_notify,
        debug_dir=args.debug_dir,
    )


def run_once(args: argparse.Namespace, s: Settings) -> int:
    if args.delay > 0:
        time.sleep(args.delay)

    try:
        image = pipeline.select_and_capture(live=s.live)
    except CaptureError as exc:
        print(t("cli.capture_error", error=exc), file=sys.stderr)
        pipeline.notify(s, title=t("capture.failed.title"), message=str(exc), kind="error", timeout_ms=8000)
        return 5
    if image is None:
        print(t("cli.cancelled"), file=sys.stderr)
        return 1

    print(t("cli.captured", w=image.width, h=image.height), file=sys.stderr)
    if args.save:
        image.save(args.save)
        print(t("cli.saved", path=args.save), file=sys.stderr)
    if args.show:
        image.show()
    if args.capture_only:
        return 0

    try:
        text = pipeline.image_to_text(image, s)
    except OCRError as exc:
        print(t("cli.ocr_error", error=exc), file=sys.stderr)
        pipeline.notify(s, title=t("status.ocr_failed.title"), message=str(exc), kind="error", timeout_ms=8000)
        return 2

    if not text:
        print(t("cli.no_text"), file=sys.stderr)
        pipeline.notify(s, title=t("status.empty.title"), message=t("status.empty.msg"), kind="warning")
        return 3

    print(text)  # stdout: başka araçlara yönlendirilebilir (python main.py --once > out.txt)

    if args.no_copy:
        pipeline.notify(s, title=t("status.extracted.title"), message=t("status.extracted.msg", n=len(text)),
                        preview=text)
        return 0
    return 0 if pipeline.deliver_text(text, s) else 4


def manage_gnome_shortcut(args: argparse.Namespace) -> int:
    from hotkey import HotkeyError, parse_combo

    try:
        if args.uninstall_gnome_shortcut:
            gnome_shortcut.uninstall()
            app_identity.revoke_screenshot_permission()
            app_identity.remove_desktop_file()
            print(t("gnome.removed"), file=sys.stderr)
            return 0
        combo = parse_combo(args.hotkey)
        gnome_shortcut.install(combo)
        # Tepsi uygulaması GNOME'un izin penceresini açamaz (odakta değil); izni burada ver
        app_identity.install_desktop_file()
        app_identity.grant_screenshot_permission()
        print(t("gnome.installed", combo=combo), file=sys.stderr)
        return 0
    except HotkeyError as exc:
        print(t("cli.bad_hotkey", error=exc), file=sys.stderr)
        return 2
    except Exception as exc:  # gsettings/D-Bus hataları (OSError, CalledProcessError, GLib.Error)
        print(t("gnome.failed", error=exc), file=sys.stderr)
        return 6


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    capture.enable_dpi_awareness()  # Tk penceresi açılmadan önce olmalı
    settings = settings_from_args(args)

    if args.install_gnome_shortcut or args.uninstall_gnome_shortcut:
        return manage_gnome_shortcut(args)

    if args.trigger:
        if send_trigger():  # tepsi uygulaması açık: seçimi o başlatır
            return 0
        return run_once(args, settings)

    if args.once:
        return run_once(args, settings)

    from hotkey import HotkeyError
    from tray_app import TrayApp

    try:
        app = TrayApp(settings, hotkey=args.hotkey)
    except HotkeyError as exc:
        print(t("cli.bad_hotkey", error=exc), file=sys.stderr)
        return 2
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
