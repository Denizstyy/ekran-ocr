"""Arayüz dili (Türkçe / English).

Kullanım:
    from i18n import t, set_language
    set_language("en")              # veya "auto"
    t("status.copied.msg", n=42)    # -> "42 characters copied to clipboard"

Dil varsayılan olarak sistemden algılanır: Türkçe sistemlerde "tr", diğerlerinde "en".
Not: Bu modül yalnızca ARAYÜZ metinleri içindir; OCR dilleri (tur+eng) ayrı bir ayardır.
"""

from __future__ import annotations

import locale
import os
import sys

SUPPORTED = ("tr", "en")
FALLBACK = "en"

STRINGS: dict[str, dict[str, str]] = {
    # --- seçim ekranı
    "overlay.hint": {
        "tr": "Sürükleyerek alan seçin  •  Esc / sağ tık: iptal",
        "en": "Drag to select an area  •  Esc / right-click: cancel",
    },
    # --- durum penceresi / bildirimler
    "status.copied.title": {"tr": "Metin kopyalandı", "en": "Text copied"},
    "status.copied.msg": {"tr": "{n} karakter panoya kopyalandı", "en": "{n} characters copied to clipboard"},
    "status.history.title": {"tr": "Geçmişten kopyalandı", "en": "Copied from history"},
    "status.extracted.title": {"tr": "Metin çıkarıldı", "en": "Text extracted"},
    "status.extracted.msg": {"tr": "{n} karakter (panoya kopyalanmadı)", "en": "{n} characters (not copied to clipboard)"},
    "status.empty.title": {"tr": "Metin bulunamadı", "en": "No text found"},
    "status.empty.msg": {
        "tr": "Daha geniş bir alan seçmeyi veya --psm 6 / --psm 7 denemeyi düşünün.",
        "en": "Try selecting a larger area, or use --psm 6 / --psm 7.",
    },
    "status.ocr_failed.title": {"tr": "OCR başarısız", "en": "OCR failed"},
    "status.copy_failed.title": {"tr": "Panoya kopyalanamadı", "en": "Could not copy to clipboard"},
    "status.copy_failed.msg": {
        "tr": "Metni aşağıdan görebilir ya da konsol çıktısından alabilirsiniz.",
        "en": "You can see the text below or take it from the console output.",
    },
    "status.hotkey_failed.title": {"tr": "Kısayol kaydedilemedi", "en": "Could not register hotkey"},
    "status.hotkey_failed.msg": {
        "tr": "{error} Tepsi menüsünden yine kullanabilir ya da --hotkey ile başka bir kısayol seçebilirsiniz.",
        "en": "{error} You can still use the tray menu, or pick another shortcut with --hotkey.",
    },
    # --- tepsi menüsü
    "tray.title": {"tr": "Ekran OCR ({combo})", "en": "Screen OCR ({combo})"},
    "tray.capture": {"tr": "Alan Seç ve Metni Kopyala ({combo})", "en": "Select Area and Copy Text ({combo})"},
    "tray.history": {"tr": "Son kopyalananlar", "en": "Recent copies"},
    "tray.history.empty": {"tr": "(henüz yok)", "en": "(none yet)"},
    "tray.history.clear": {"tr": "Geçmişi temizle", "en": "Clear history"},
    "tray.ocr_lang.tur+eng": {"tr": "OCR dili: TR+EN", "en": "OCR language: TR+EN"},
    "tray.ocr_lang.eng": {"tr": "OCR dili: EN", "en": "OCR language: EN"},
    "tray.ui_lang": {"tr": "Arayüz dili", "en": "Interface language"},
    "tray.quit": {"tr": "Çıkış", "en": "Quit"},
    "tray.running": {
        "tr": "Ekran OCR çalışıyor. Kısayol: {combo}  (çıkış: tepsi menüsü)",
        "en": "Screen OCR is running. Hotkey: {combo}  (quit from the tray menu)",
    },
    # --- OCR
    "ocr.no_pytesseract": {
        "tr": "pytesseract kurulu değil: pip install -r requirements.txt",
        "en": "pytesseract is not installed: pip install -r requirements.txt",
    },
    "ocr.not_found": {
        "tr": "Tesseract bulunamadı. Kurun ve PATH'e ekleyin ya da TESSERACT_CMD ortam değişkenine tesseract yolunu yazın.",
        "en": "Tesseract was not found. Install it and add it to PATH, or set the TESSERACT_CMD environment variable to its path.",
    },
    "ocr.lang_missing": {
        "tr": "Dil paketleri kurulu değil: {langs}. Linux: sudo apt install tesseract-ocr-tur tesseract-ocr-eng | Windows: kurulumda 'Turkish' dil paketini seçin.",
        "en": "Language data not installed: {langs}. Linux: sudo apt install tesseract-ocr-tur tesseract-ocr-eng | Windows: select the 'Turkish' language data during setup.",
    },
    "ocr.lang_skipped": {"tr": "Uyarı: kurulu olmayan diller atlandı: {langs}", "en": "Warning: skipped languages that are not installed: {langs}"},
    "ocr.tesseract_error": {"tr": "Tesseract hatası: {error}", "en": "Tesseract error: {error}"},
    # --- yakalama
    "capture.no_mss": {
        "tr": "'mss' kütüphanesi bulunamadı. Kurulum: pip install -r requirements.txt",
        "en": "The 'mss' library was not found. Install with: pip install -r requirements.txt",
    },
    "capture.failed.title": {"tr": "Ekran görüntüsü alınamadı", "en": "Could not take a screenshot"},
    "capture.portal_denied": {
        "tr": "Ekran görüntüsü izni yok. Bir kez çalıştırın: python main.py --install-gnome-shortcut",
        "en": "No screenshot permission. Run once: python main.py --install-gnome-shortcut",
    },
    "capture.not_set_up": {
        "tr": "Uygulama GNOME'a tanıtılamadı ({error}). Bir kez çalıştırın: python main.py --install-gnome-shortcut",
        "en": "Could not register the app with GNOME ({error}). Run once: python main.py --install-gnome-shortcut",
    },
    "capture.portal_failed": {
        "tr": "Ekran görüntüsü alınamadı ({error}). İzin için bir kez çalıştırın: python main.py --install-gnome-shortcut",
        "en": "Could not take a screenshot ({error}). To grant permission, run once: python main.py --install-gnome-shortcut",
    },
    "capture.portal_timeout": {
        "tr": "Ekran görüntüsü servisi yanıt vermedi (xdg-desktop-portal çalışıyor mu?).",
        "en": "The screenshot service did not respond (is xdg-desktop-portal running?).",
    },
    "capture.no_gi": {
        "tr": "Wayland için python3-gi gerekli: sudo apt install python3-gi; venv'i --system-site-packages ile oluşturun.",
        "en": "python3-gi is required on Wayland: sudo apt install python3-gi; create the venv with --system-site-packages.",
    },
    "capture.wayland_no_live": {
        "tr": "Uyarı: Wayland'de --live desteklenmiyor, dondurulmuş görüntü kullanılıyor.",
        "en": "Warning: --live is not supported on Wayland, using a frozen screenshot.",
    },
    "capture.empty_region": {"tr": "Boş bölge yakalanamaz: {region}", "en": "Cannot capture an empty region: {region}"},
    "capture.off_screen": {"tr": "Bölge ekran dışında: {region}", "en": "Region is off screen: {region}"},
    # --- pano
    "clipboard.failed": {
        "tr": "Uyarı: metin panoya kopyalanamadı. Linux'ta xclip/xsel (X11) veya wl-clipboard (Wayland) kurun.",
        "en": "Warning: could not copy text to clipboard. On Linux, install xclip/xsel (X11) or wl-clipboard (Wayland).",
    },
    "status.window_failed": {"tr": "Durum penceresi gösterilemedi: {error}", "en": "Could not show status window: {error}"},
    # --- kısayol
    "hotkey.empty": {"tr": "Boş kısayol", "en": "Empty hotkey"},
    "hotkey.unknown_mod": {"tr": "Bilinmeyen değiştirici tuş: {mods}", "en": "Unknown modifier key: {mods}"},
    "hotkey.need_mod": {
        "tr": "Kısayolda en az bir değiştirici (ctrl/alt/shift/win) olmalı",
        "en": "The hotkey needs at least one modifier (ctrl/alt/shift/win)",
    },
    "hotkey.bad_key": {
        "tr": "Desteklenmeyen tuş: {key!r} (a-z, 0-9 veya F1-F24 kullanın)",
        "en": "Unsupported key: {key!r} (use a-z, 0-9 or F1-F24)",
    },
    "hotkey.taken": {"tr": "{combo} başka bir uygulama tarafından kullanılıyor.", "en": "{combo} is already used by another application."},
    "hotkey.register_failed": {"tr": "{combo} kaydedilemedi (Windows hata kodu {code}).", "en": "Could not register {combo} (Windows error code {code})."},
    "hotkey.no_pynput": {"tr": "pynput kurulu değil: pip install -r requirements.txt", "en": "pynput is not installed: pip install -r requirements.txt"},
    "hotkey.listener_failed": {
        "tr": "Klavye dinleyicisi başlatılamadı: {error} (Linux'ta X11 oturumu gerekir)",
        "en": "Could not start the keyboard listener: {error} (Linux needs an X11 session)",
    },
    "trigger.already_running": {"tr": "Ekran OCR zaten çalışıyor.", "en": "Ekran OCR is already running."},
    "trigger.bind_failed": {"tr": "Tetik soketi açılamadı: {error}", "en": "Could not open the trigger socket: {error}"},
    "hotkey.handler_error": {"tr": "Kısayol işleyicisinde hata: {error}", "en": "Error in hotkey handler: {error}"},
    # --- komut satırı
    "cli.description": {
        "tr": "Ekran bölgesinden OCR ile metin çıkarıp panoya kopyalar",
        "en": "Extracts text from a screen region with OCR and copies it to the clipboard",
    },
    "cli.once": {"tr": "Tepsi yerine tek seferlik çalış", "en": "Run once instead of staying in the tray"},
    "cli.hotkey": {"tr": "Tepsi modunda global kısayol (varsayılan: ctrl+shift+x)", "en": "Global hotkey in tray mode (default: ctrl+shift+x)"},
    "cli.trigger": {
        "tr": "Çalışan uygulamada seçimi başlat (uygulama kapalıysa tek seferlik çalışır); Wayland kısayolu bunu çağırır",
        "en": "Start a selection in the running app (runs once if it is not running); the Wayland shortcut calls this",
    },
    "cli.install_gnome": {
        "tr": "GNOME'a --hotkey kısayolunu ekle, ekran görüntüsü izni ver (Wayland için) ve çık",
        "en": "Add the --hotkey shortcut to GNOME and grant screenshot permission (for Wayland), then exit",
    },
    "cli.uninstall_gnome": {"tr": "GNOME kısayolunu kaldır ve çık", "en": "Remove the GNOME shortcut and exit"},
    "gnome.installed": {
        "tr": "GNOME kısayolu kuruldu: {combo}. Ekran görüntüsü izni verildi. Uygulamayı tepsi modunda başlatıp kısayola basabilirsiniz.",
        "en": "GNOME shortcut installed: {combo}. Screenshot permission granted. Start the app in tray mode and press the shortcut.",
    },
    "gnome.removed": {"tr": "GNOME kısayolu ve ekran görüntüsü izni kaldırıldı.", "en": "GNOME shortcut and screenshot permission removed."},
    "gnome.failed": {"tr": "GNOME kısayolu değiştirilemedi: {error}", "en": "Could not change the GNOME shortcut: {error}"},
    "gnome.reminder.title": {"tr": "Kısayol kurulu değil", "en": "Shortcut not installed"},
    "gnome.reminder.msg": {
        "tr": "Wayland'de kısayol GNOME ayarlarından gelir. Bir kez çalıştırın: python main.py --install-gnome-shortcut",
        "en": "On Wayland the shortcut comes from GNOME settings. Run once: python main.py --install-gnome-shortcut",
    },
    "cli.ui_lang": {"tr": "Arayüz dili: auto, tr, en (varsayılan: auto)", "en": "Interface language: auto, tr, en (default: auto)"},
    "cli.group.capture": {"tr": "yakalama", "en": "capture"},
    "cli.group.ocr": {"tr": "OCR", "en": "OCR"},
    "cli.group.output": {"tr": "çıktı", "en": "output"},
    "cli.live": {"tr": "Ekranı dondurmadan canlı yarı saydam overlay kullan", "en": "Use a live semi-transparent overlay instead of freezing the screen"},
    "cli.delay": {"tr": "[--once] Başlamadan önce beklenecek saniye", "en": "[--once] Seconds to wait before starting"},
    "cli.save": {"tr": "[--once] Yakalanan görüntüyü kaydet", "en": "[--once] Save the captured image"},
    "cli.show": {"tr": "[--once] Yakalanan görüntüyü görüntüleyicide aç", "en": "[--once] Open the captured image in the default viewer"},
    "cli.capture_only": {"tr": "[--once] OCR yapma, yalnızca yakala", "en": "[--once] Capture only, skip OCR"},
    "cli.lang": {"tr": "Tesseract dilleri (varsayılan: {default})", "en": "Tesseract languages (default: {default})"},
    "cli.psm": {"tr": "Sayfa düzeni: 3=otomatik, 6=tek blok, 7=tek satır", "en": "Page segmentation: 3=auto, 6=single block, 7=single line"},
    "cli.scale": {"tr": "Ön işlemede büyütme oranı (varsayılan: 2)", "en": "Upscale factor for preprocessing (default: 2)"},
    "cli.no_invert": {"tr": "Koyu tema algılansa da renkleri ters çevirme", "en": "Don't invert colours even if a dark theme is detected"},
    "cli.keep_lines": {"tr": "Satır sonlarını olduğu gibi bırak", "en": "Keep line breaks as they are"},
    "cli.debug_dir": {"tr": "Ham ve ön işlenmiş görüntüleri buraya kaydet", "en": "Save raw and preprocessed images here"},
    "cli.no_copy": {"tr": "[--once] Panoya kopyalama", "en": "[--once] Don't copy to clipboard"},
    "cli.no_notify": {"tr": "Durum penceresi gösterme", "en": "Don't show the status window"},
    "cli.cancelled": {"tr": "Seçim iptal edildi.", "en": "Selection cancelled."},
    "cli.captured": {"tr": "Yakalandı: {w}x{h} px", "en": "Captured: {w}x{h} px"},
    "cli.saved": {"tr": "Kaydedildi: {path}", "en": "Saved: {path}"},
    "cli.ocr_error": {"tr": "OCR hatası: {error}", "en": "OCR error: {error}"},
    "cli.no_text": {"tr": "Seçilen alanda metin bulunamadı.", "en": "No text found in the selected area."},
    "cli.capture_error": {"tr": "Ekran görüntüsü alınamadı: {error}", "en": "Could not take a screenshot: {error}"},
    "cli.bad_hotkey": {"tr": "Geçersiz kısayol: {error}", "en": "Invalid hotkey: {error}"},
    "cli.no_pystray": {"tr": "pystray kurulu değil: pip install -r requirements.txt", "en": "pystray is not installed: pip install -r requirements.txt"},
}

LANGUAGE_NAMES = {"tr": "Türkçe", "en": "English"}

_current = FALLBACK


def _from_locale_name(name: str | None) -> str | None:
    if not name:
        return None
    name = name.lower()
    if name in ("c", "posix") or name.startswith("c."):
        return None
    return "tr" if name.startswith(("tr", "turkish")) else "en"


def detect_system_language() -> str:
    """Sistem dilini 'tr' veya 'en' olarak döndürür."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        lang = _from_locale_name(os.environ.get(var))
        if lang:
            return lang
    if sys.platform == "win32":
        try:
            import ctypes

            langid = ctypes.windll.kernel32.GetUserDefaultUILanguage()
            return "tr" if (langid & 0x3FF) == 0x1F else "en"  # 0x1F = LANG_TURKISH
        except (AttributeError, OSError):
            pass
    try:
        lang = _from_locale_name(locale.getlocale()[0])
        if lang:
            return lang
    except ValueError:
        pass
    return FALLBACK


def set_language(code: str) -> str:
    """'tr', 'en' veya 'auto'. Geçerli dili döndürür."""
    global _current
    code = (code or "auto").lower()
    _current = detect_system_language() if code == "auto" else (code if code in SUPPORTED else FALLBACK)
    return _current


def get_language() -> str:
    return _current


def t(key: str, /, **kwargs) -> str:  # "/" sayesinde metinlerde {key} yer tutucusu da kullanılabilir
    entry = STRINGS.get(key)
    if entry is None:
        return key  # eksik anahtar: görünür olsun ki fark edilsin
    text = entry.get(_current) or entry[FALLBACK]
    return text.format(**kwargs) if kwargs else text


set_language("auto")
