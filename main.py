"""Ekran Görüntüsü ve OCR Metin Çıkarıcı — giriş noktası.

Varsayılan: sistem tepsisinde arka planda çalışır (global kısayol + menü).
--once: tek seferlik çalıştırma (seç -> OCR -> panoya kopyala -> çık).

Örnekler:
    python main.py                        # tepsi modu, kısayol Ctrl+Shift+X
    python main.py --hotkey ctrl+alt+t    # farklı kısayol
    python main.py --once                 # tek seferlik
    python main.py --once --capture-only --show   # yalnızca yakala ve göster
    python main.py --once --debug-dir debug       # ham/ön işlenmiş görüntüleri kaydet
"""

from __future__ import annotations

import argparse
import sys
import time

import capture
import pipeline
from ocr import DEFAULT_LANG
from pipeline import OCRError, Settings


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Ekran bölgesinden OCR ile metin çıkarıp panoya kopyalar")
    p.add_argument("--once", action="store_true", help="Tepsi yerine tek seferlik çalış")
    p.add_argument("--hotkey", default="ctrl+shift+x", help="Tepsi modunda global kısayol (varsayılan: ctrl+shift+x)")

    g = p.add_argument_group("yakalama")
    g.add_argument("--live", action="store_true", help="Ekranı dondurmadan canlı yarı saydam overlay kullan")
    g.add_argument("--delay", type=float, default=0.0, help="[--once] Başlamadan önce beklenecek saniye")
    g.add_argument("--save", metavar="DOSYA", help="[--once] Yakalanan görüntüyü kaydet")
    g.add_argument("--show", action="store_true", help="[--once] Yakalanan görüntüyü görüntüleyicide aç")
    g.add_argument("--capture-only", action="store_true", help="[--once] OCR yapma, yalnızca yakala")

    o = p.add_argument_group("OCR")
    o.add_argument("--lang", default=DEFAULT_LANG, help=f"Tesseract dilleri (varsayılan: {DEFAULT_LANG})")
    o.add_argument("--psm", type=int, default=3, help="Sayfa düzeni: 3=otomatik, 6=tek blok, 7=tek satır")
    o.add_argument("--scale", type=float, default=2.0, help="Ön işlemede büyütme oranı (varsayılan: 2)")
    o.add_argument("--no-invert", action="store_true", help="Koyu tema algılansa da renkleri ters çevirme")
    o.add_argument("--keep-lines", action="store_true", help="Satır sonlarını olduğu gibi bırak")
    o.add_argument("--debug-dir", metavar="KLASÖR", help="Ham ve ön işlenmiş görüntüleri buraya kaydet")

    out = p.add_argument_group("çıktı")
    out.add_argument("--no-copy", action="store_true", help="[--once] Panoya kopyalama")
    out.add_argument("--no-notify", action="store_true", help="Durum penceresi gösterme")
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

    image = pipeline.select_and_capture(live=s.live)
    if image is None:
        print("Seçim iptal edildi.", file=sys.stderr)
        return 1

    print(f"Yakalandı: {image.width}x{image.height} px", file=sys.stderr)
    if args.save:
        image.save(args.save)
        print(f"Kaydedildi: {args.save}", file=sys.stderr)
    if args.show:
        image.show()
    if args.capture_only:
        return 0

    try:
        text = pipeline.image_to_text(image, s)
    except OCRError as exc:
        print(f"OCR hatası: {exc}", file=sys.stderr)
        pipeline.notify(s, title="OCR başarısız", message=str(exc), kind="error", timeout_ms=8000)
        return 2

    if not text:
        print("Seçilen alanda metin bulunamadı.", file=sys.stderr)
        pipeline.notify(s, title="Metin bulunamadı",
                        message="Daha geniş bir alan seçmeyi veya --psm 6 / --psm 7 denemeyi düşünün.",
                        kind="warning")
        return 3

    print(text)  # stdout: başka araçlara yönlendirilebilir (python main.py --once > out.txt)

    if args.no_copy:
        pipeline.notify(s, title="Metin çıkarıldı", message=f"{len(text)} karakter (panoya kopyalanmadı)",
                        preview=text)
        return 0
    return 0 if pipeline.deliver_text(text, s) else 4


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    capture.enable_dpi_awareness()  # Tk penceresi açılmadan önce olmalı
    settings = settings_from_args(args)

    if args.once:
        return run_once(args, settings)

    from hotkey import HotkeyError
    from tray_app import TrayApp

    try:
        app = TrayApp(settings, hotkey=args.hotkey)
    except HotkeyError as exc:
        print(f"Geçersiz kısayol: {exc}", file=sys.stderr)
        return 2
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
