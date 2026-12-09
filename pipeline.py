"""Yakala -> OCR -> temizle -> panoya kopyala akışı.

Hem tek seferlik komut satırı modu (main.py --once) hem de tepsi uygulaması
(tray_app.py) bu fonksiyonları kullanır. Buradaki tkinter işleri (overlay, durum
penceresi) çağrıldıkları iş parçacığında çalışır; tepsi modunda bu her zaman
tek bir "worker" iş parçacığıdır.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

import capture
from clipboard import copy_with_pyperclip
from i18n import t
from platform_info import is_wayland
from ocr import DEFAULT_LANG, OCRError, extract_text
from overlay import RegionSelector
from preprocess import PreprocessOptions, preprocess
from text_cleaner import clean_text

CaptureError = capture.CaptureError

__all__ = ["Settings", "OCRError", "CaptureError", "select_and_capture", "image_to_text", "deliver_text", "notify"]


@dataclass
class Settings:
    lang: str = DEFAULT_LANG
    psm: int = 3
    scale: float = 2.0
    invert_dark: bool = True
    join_lines: bool = True
    live: bool = False
    notify: bool = True
    debug_dir: str | None = None


def select_and_capture(live: bool = False) -> Image.Image | None:
    """Kullanıcıya bölge seçtirir ve görüntüyü bellekte döndürür; iptalde None.
    Ekran alınamazsa capture.CaptureError fırlatır."""
    if live and is_wayland():
        print(t("capture.wayland_no_live"), file=sys.stderr)
        live = False
    if live:
        screen = capture.get_virtual_screen()
        region = RegionSelector(screen).select()
        if region is None:
            return None
        time.sleep(0.15)  # overlay'in kapanma animasyonu (compositor) bitsin
        return capture.grab_region(region)

    snapshot, screen = capture.grab_virtual_screen()
    region = RegionSelector(screen, background=snapshot).select()
    if region is None:
        return None
    return capture.crop_from_snapshot(snapshot, screen, region)


def image_to_text(image: Image.Image, s: Settings) -> str:
    """Ön işleme + OCR + temizleme. Hata durumunda OCRError fırlatır."""
    processed = preprocess(image, PreprocessOptions(scale=s.scale, invert_dark=s.invert_dark))
    if s.debug_dir:
        out = Path(s.debug_dir)
        out.mkdir(parents=True, exist_ok=True)
        image.save(out / "1_raw.png")
        processed.save(out / "2_processed.png")
    raw = extract_text(processed, lang=s.lang, psm=s.psm)
    return clean_text(raw, join_lines=s.join_lines)


def notify(s: Settings, **kwargs) -> bool:
    """Ayarlarda bildirim açıksa durum penceresini gösterir."""
    if not s.notify:
        return False
    return show_status_safe(**kwargs)


def show_status_safe(**kwargs) -> bool:
    try:
        from status_window import show_status

        return show_status(**kwargs)
    except Exception as exc:  # bildirim hatası ana işi bozmasın
        print(t("status.window_failed", error=exc), file=sys.stderr)
        return False


def deliver_text(text: str, s: Settings, interrupt=None, title: str | None = None) -> bool:
    """Metni panoya kopyalar ve bildirir. Başarılıysa True.

    pyperclip çalışmazsa tkinter panosuna düşer; bunun için durum penceresi
    bildirim kapalı olsa bile gösterilir (Tk örneği gerekir)."""
    title = title or t("status.copied.title")
    message = t("status.copied.msg", n=len(text))
    if copy_with_pyperclip(text):
        notify(s, title=title, message=message, preview=text, interrupt=interrupt)
        return True

    copied = show_status_safe(title=title, message=message, preview=text, timeout_ms=6000,
                              tk_clipboard_text=text, interrupt=interrupt)
    if not copied:
        print(t("clipboard.failed"), file=sys.stderr)
    return copied
