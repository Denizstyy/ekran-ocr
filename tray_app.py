"""Sistem tepsisi uygulaması: arka planda çalışır, global kısayol ve tepsi menüsüyle
ekran bölgesinden OCR yapar, sonucu panoya kopyalar ve son 5 metni hatırlar.

İş parçacıkları:
  * Ana iş parçacığı  : pystray olay döngüsü (tepsi simgesi + menü)
  * hotkey            : global kısayol dinleyicisi -> worker'a iş bırakır
  * capture-worker    : TÜM tkinter işleri (overlay, durum penceresi) + OCR, sırayla
Tkinter yalnızca worker iş parçacığında kullanıldığı için thread güvenliği korunur.
"""

from __future__ import annotations

import queue
import sys
import threading
import traceback
from collections import deque
from typing import Callable

from PIL import Image, ImageDraw

import gnome_shortcut
import i18n
import pipeline
from hotkey import HotkeyError, create_hotkey, parse_combo
from i18n import t
from pipeline import CaptureError, OCRError, Settings
from platform_info import is_gnome, is_wayland
from trigger import AlreadyRunning

HISTORY_SIZE = 5
MENU_PREVIEW_CHARS = 45
OCR_LANGUAGES = ("tur+eng", "eng")


# ---------------------------------------------------------------- geçmiş
class History:
    """Thread-safe, en yeni başta olacak şekilde son N metin."""

    def __init__(self, size: int = HISTORY_SIZE):
        self._items: deque[str] = deque(maxlen=size)
        self._lock = threading.Lock()

    def add(self, text: str) -> None:
        with self._lock:
            if text in self._items:  # aynı metin tekrar gelirse başa taşı
                self._items.remove(text)
            self._items.appendleft(text)

    def snapshot(self) -> list[str]:
        with self._lock:
            return list(self._items)

    def clear(self) -> None:
        with self._lock:
            self._items.clear()


def menu_label(text: str, limit: int = MENU_PREVIEW_CHARS) -> str:
    flat = " ".join(text.split())
    if len(flat) > limit:
        flat = flat[: limit - 1] + "…"
    return flat.replace("&", "&&")  # Windows menülerinde & kısayol harfi sayılır


# ---------------------------------------------------------------- worker
class CaptureWorker(threading.Thread):
    """Yakalama/OCR/bildirim işlerini tek iş parçacığında sırayla yürütür."""

    def __init__(self, settings: Settings, history: History, on_history_change: Callable[[], None]):
        super().__init__(name="capture-worker", daemon=True)
        self.settings = settings
        self.history = history
        self.on_history_change = on_history_change
        self._jobs: queue.Queue = queue.Queue()
        self._interrupt = threading.Event()  # açık durum penceresini kapatır
        self._lock = threading.Lock()
        self._phase = "idle"  # idle | selecting | ocr | notifying
        self._capture_pending = False

    # Diğer iş parçacıklarından çağrılır -------------------------------
    def request_capture(self) -> bool:
        """Yeni yakalama ister. Seçim/OCR sürüyorsa yok sayılır (çift basma koruması);
        yalnızca bildirim açıksa bildirim kapatılıp hemen yeni seçim başlar."""
        with self._lock:
            if self._capture_pending or self._phase in ("selecting", "ocr"):
                return False
            self._capture_pending = True
        self._interrupt.set()
        self._jobs.put(("capture", None))
        return True

    def request_copy(self, text: str) -> None:
        self._interrupt.set()
        self._jobs.put(("copy", text))

    def request_notice(self, title: str, message: str, kind: str = "warning") -> None:
        self._jobs.put(("notice", (title, message, kind)))

    def stop(self) -> None:
        self._interrupt.set()
        self._jobs.put(None)

    # Worker iş parçacığı ------------------------------------------------
    def run(self) -> None:
        while (job := self._jobs.get()) is not None:
            kind, payload = job
            self._interrupt.clear()
            try:
                if kind == "capture":
                    self._do_capture()
                elif kind == "copy":
                    self._set_phase("notifying")
                    pipeline.deliver_text(payload, self.settings, self._interrupt,
                                          title=t("status.history.title"))
                elif kind == "notice":
                    title, message, level = payload
                    self._set_phase("notifying")
                    pipeline.show_status_safe(title=title, message=message, kind=level,
                                              timeout_ms=8000, interrupt=self._interrupt)
            except Exception:
                traceback.print_exc()
            finally:
                self._set_phase("idle")

    def _set_phase(self, phase: str) -> None:
        with self._lock:
            self._phase = phase

    def _do_capture(self) -> None:
        with self._lock:
            self._capture_pending = False
            self._phase = "selecting"

        try:
            image = pipeline.select_and_capture(live=self.settings.live)
        except CaptureError as exc:
            self._set_phase("notifying")
            pipeline.show_status_safe(title=t("capture.failed.title"), message=str(exc), kind="error",
                                      timeout_ms=8000, interrupt=self._interrupt)
            return
        if image is None:
            return  # kullanıcı iptal etti

        self._set_phase("ocr")
        try:
            text = pipeline.image_to_text(image, self.settings)
        except OCRError as exc:
            self._set_phase("notifying")
            pipeline.show_status_safe(title=t("status.ocr_failed.title"), message=str(exc), kind="error",
                                      timeout_ms=8000, interrupt=self._interrupt)
            return

        self._set_phase("notifying")
        if not text:
            pipeline.notify(self.settings, title=t("status.empty.title"),
                            message=t("status.empty.msg"), kind="warning",
                            interrupt=self._interrupt)
            return

        self.history.add(text)
        self.on_history_change()
        pipeline.deliver_text(text, self.settings, self._interrupt)


# ---------------------------------------------------------------- simge
def create_icon_image(size: int = 64) -> Image.Image:
    """Harici dosya gerektirmeyen tepsi simgesi: seçim köşeleri içinde metin satırları."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    s = size / 64
    d.rounded_rectangle((2 * s, 2 * s, 62 * s, 62 * s), radius=12 * s, fill=(0, 132, 214, 255))
    white = (255, 255, 255, 255)
    w, L = max(1, round(4 * s)), 14 * s  # köşe çizgisi kalınlığı ve uzunluğu
    for (x, y, dx, dy) in [(12, 12, 1, 1), (52, 12, -1, 1), (12, 52, 1, -1), (52, 52, -1, -1)]:
        x, y = x * s, y * s
        d.line((x, y, x + dx * L, y), fill=white, width=w)
        d.line((x, y, x, y + dy * L), fill=white, width=w)
    for i, length in enumerate((24, 18, 22)):  # metin satırları
        y = (25 + i * 7) * s
        d.rounded_rectangle((20 * s, y, (20 + length) * s, y + 3 * s), radius=1.5 * s, fill=white)
    return img


# ---------------------------------------------------------------- tepsi
class TrayApp:
    def __init__(self, settings: Settings, hotkey: str = "ctrl+shift+x"):
        try:
            import pystray
        except ImportError:
            raise SystemExit(t("cli.no_pystray")) from None
        self._pystray = pystray

        self.settings = settings
        self.combo = parse_combo(hotkey)
        self.history = History()
        self.worker = CaptureWorker(settings, self.history, self._refresh_menu)
        self.hotkey = create_hotkey(self.combo, self.worker.request_capture)
        self.icon = pystray.Icon(
            "ekran-ocr",
            icon=create_icon_image(),
            title=t("tray.title", combo=self.combo),
            menu=self._build_menu(),
        )

    # Menü ----------------------------------------------------------------
    # Metinler fonksiyon olarak verilir; pystray her menü güncellemesinde yeniden
    # çağırır, böylece arayüz dili değişince menü de anında değişir.
    def _build_menu(self):
        Menu, Item = self._pystray.Menu, self._pystray.MenuItem

        def ocr_lang_item(code: str):
            return Item(lambda item: t(f"tray.ocr_lang.{code}"),
                        lambda icon, item: self._set_ocr_lang(code),
                        checked=lambda item: self.settings.lang == code, radio=True)

        def ui_lang_item(code: str):
            return Item(i18n.LANGUAGE_NAMES[code],
                        lambda icon, item: self._set_ui_lang(code),
                        checked=lambda item: i18n.get_language() == code, radio=True)

        return Menu(
            Item(lambda item: t("tray.capture", combo=self.combo),
                 lambda icon, item: self.worker.request_capture(), default=True),
            Item(lambda item: t("tray.history"), Menu(self._history_items)),
            Menu.SEPARATOR,
            *(ocr_lang_item(code) for code in OCR_LANGUAGES),
            Item(lambda item: t("tray.ui_lang"), Menu(*(ui_lang_item(c) for c in i18n.SUPPORTED))),
            Menu.SEPARATOR,
            Item(lambda item: t("tray.quit"), lambda icon, item: self.quit()),
        )

    def _history_items(self):
        """Alt menü her açılışta yeniden üretilir."""
        Item = self._pystray.MenuItem
        items = self.history.snapshot()
        if not items:
            yield Item(t("tray.history.empty"), None, enabled=False)
            return
        for i, text in enumerate(items, start=1):
            yield Item(f"{i}. {menu_label(text)}", self._make_copy_action(text))
        yield self._pystray.Menu.SEPARATOR
        yield Item(t("tray.history.clear"), lambda icon, item: self._clear_history())

    def _make_copy_action(self, text: str):
        return lambda icon, item: self.worker.request_copy(text)

    def _set_ocr_lang(self, code: str) -> None:
        self.settings.lang = code
        self._refresh_menu()

    def _set_ui_lang(self, code: str) -> None:
        i18n.set_language(code)
        try:
            self.icon.title = t("tray.title", combo=self.combo)
        except Exception:
            pass
        self._refresh_menu()

    def _clear_history(self) -> None:
        self.history.clear()
        self._refresh_menu()

    def _refresh_menu(self) -> None:
        try:
            self.icon.update_menu()
        except Exception:
            pass  # bazı arka uçlar menü güncellemeyi desteklemez; bir sonraki açılışta güncel

    # Yaşam döngüsü -------------------------------------------------------
    def run(self) -> int:
        """Çıkışa kadar çalışır; başka bir kopya zaten açıksa hemen 1 döndürür."""
        self.worker.start()
        try:
            self.hotkey.start()
            print(t("tray.running", combo=self.combo), file=sys.stderr)
        except AlreadyRunning as exc:
            # İkinci bir tepsi simgesi işe yaramaz: kısayol ilk kopyaya gider
            print(exc, file=sys.stderr)
            self.worker.stop()
            return 1
        except HotkeyError as exc:
            print(f"{t('status.hotkey_failed.title')}: {exc}", file=sys.stderr)
            self.worker.request_notice(t("status.hotkey_failed.title"),
                                       t("status.hotkey_failed.msg", error=exc))
        self._remind_gnome_shortcut()
        self.icon.run()  # çıkışa kadar bloklar
        return 0

    def _remind_gnome_shortcut(self) -> None:
        """Wayland/GNOME'da kısayol GNOME ayarlarında tanımlı değilse kullanıcıyı uyarır."""
        if not (is_wayland() and is_gnome()):
            return
        try:
            installed = gnome_shortcut.is_installed()
        except Exception:
            return  # gsettings yoksa/bozuksa sessiz geç; uygulama yine de çalışır
        if not installed:
            self.worker.request_notice(t("gnome.reminder.title"), t("gnome.reminder.msg"))

    def quit(self) -> None:
        try:
            self.hotkey.stop()
        finally:
            self.worker.stop()
            self.icon.stop()
