"""Global (sistem genelinde) kısayol tuşu.

- Windows: Win32 RegisterHotKey (ek bağımlılık yok; kombinasyon diğer uygulamalara
  iletilmez, başka bir program aynı kısayolu almışsa anlaşılır hata verir)
- Linux (X11): pynput ile klavye dinleme (root gerekmez; Wayland'de çalışmaz)
- Linux (Wayland): trigger.SocketTrigger; kısayolu masaüstü tanımlar ve
  `main.py --trigger` komutu bu sokete yazar (bkz. gnome_shortcut.py)

Kullanım:
    hk = create_hotkey("ctrl+shift+x", callback)
    hk.start()   # HotkeyError fırlatabilir
    ...
    hk.stop()

callback, kısayolun kendi iş parçacığında çağrılır; hızlı dönmeli ve thread-safe olmalı.
"""

from __future__ import annotations

import sys
import threading
from dataclasses import dataclass
from typing import Callable

from i18n import t
from platform_info import is_wayland

MODIFIERS = {"ctrl", "shift", "alt", "win"}
_MOD_ALIASES = {"control": "ctrl", "ctl": "ctrl", "option": "alt", "super": "win", "cmd": "win", "meta": "win"}


class HotkeyError(RuntimeError):
    pass


@dataclass(frozen=True)
class Combo:
    modifiers: frozenset[str]
    key: str  # 'a'..'z', '0'..'9' veya 'f1'..'f24'

    @property
    def is_function_key(self) -> bool:
        return self.key.startswith("f") and self.key[1:].isdigit()

    def __str__(self) -> str:
        order = ["ctrl", "alt", "shift", "win"]
        parts = [m.capitalize() for m in order if m in self.modifiers] + [self.key.upper()]
        return "+".join(parts)


def parse_combo(text: str) -> Combo:
    parts = [p.strip().lower() for p in text.replace(" ", "").split("+") if p.strip()]
    if not parts:
        raise HotkeyError(t("hotkey.empty"))
    *mods, key = parts
    mods = {_MOD_ALIASES.get(m, m) for m in mods}
    unknown = mods - MODIFIERS
    if unknown:
        raise HotkeyError(t("hotkey.unknown_mod", mods=", ".join(sorted(unknown))))
    if not mods:
        raise HotkeyError(t("hotkey.need_mod"))
    valid_key = (len(key) == 1 and key.isascii() and key.isalnum()) or (
        key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24
    )
    if not valid_key:
        raise HotkeyError(t("hotkey.bad_key", key=key))
    return Combo(frozenset(mods), key)


class _BaseHotkey:
    def __init__(self, combo: Combo, callback: Callable[[], None]):
        self.combo = combo
        self.callback = callback

    def _fire(self) -> None:
        try:
            self.callback()
        except Exception as exc:  # dinleyici iş parçacığı ölmesin
            print(t("hotkey.handler_error", error=exc), file=sys.stderr)


class WindowsHotkey(_BaseHotkey):
    MOD_FLAGS = {"alt": 0x0001, "ctrl": 0x0002, "shift": 0x0004, "win": 0x0008}
    MOD_NOREPEAT = 0x4000
    WM_HOTKEY = 0x0312
    WM_QUIT = 0x0012
    HOTKEY_ID = 1

    def __init__(self, combo: Combo, callback: Callable[[], None]):
        super().__init__(combo, callback)
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._ready = threading.Event()
        self._error: str | None = None

    def _vk(self) -> int:
        key = self.combo.key
        if self.combo.is_function_key:
            return 0x70 + int(key[1:]) - 1  # VK_F1 = 0x70
        return ord(key.upper())  # 'A'..'Z' ve '0'..'9' VK kodlarıyla aynı

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="hotkey-win32", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=5)
        if self._error:
            raise HotkeyError(self._error)

    def _run(self) -> None:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()

        mods = self.MOD_NOREPEAT
        for m in self.combo.modifiers:
            mods |= self.MOD_FLAGS[m]

        if not user32.RegisterHotKey(None, self.HOTKEY_ID, mods, self._vk()):
            err = kernel32.GetLastError()
            if err == 1409:  # ERROR_HOTKEY_ALREADY_REGISTERED
                self._error = t("hotkey.taken", combo=self.combo)
            else:
                self._error = t("hotkey.register_failed", combo=self.combo, code=err)
            self._ready.set()
            return

        self._ready.set()
        msg = wintypes.MSG()
        try:
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == self.WM_HOTKEY and msg.wParam == self.HOTKEY_ID:
                    self._fire()
        finally:
            user32.UnregisterHotKey(None, self.HOTKEY_ID)

    def stop(self) -> None:
        if self._thread_id is not None:
            import ctypes

            ctypes.windll.user32.PostThreadMessageW(self._thread_id, self.WM_QUIT, 0, 0)


class PynputHotkey(_BaseHotkey):
    """pynput tabanlı kısayol. Kendi eşleştiricimizi kullanıyoruz çünkü Ctrl basılıyken
    bazı platformlar harfi kontrol karakteri (Ctrl+X -> '\\x18') olarak bildirir."""

    def __init__(self, combo: Combo, callback: Callable[[], None]):
        super().__init__(combo, callback)
        self._listener = None
        self._held: set[str] = set()

    def start(self) -> None:
        try:
            from pynput import keyboard
        except ImportError:
            raise HotkeyError(t("hotkey.no_pynput")) from None

        K = keyboard.Key
        modmap = {}
        for name, mod in [("ctrl", "ctrl"), ("ctrl_l", "ctrl"), ("ctrl_r", "ctrl"),
                          ("shift", "shift"), ("shift_l", "shift"), ("shift_r", "shift"),
                          ("alt", "alt"), ("alt_l", "alt"), ("alt_r", "alt"), ("alt_gr", "alt"),
                          ("cmd", "win"), ("cmd_l", "win"), ("cmd_r", "win")]:
            if hasattr(K, name):
                modmap[getattr(K, name)] = mod

        target_fn = getattr(K, self.combo.key, None) if self.combo.is_function_key else None

        def matches(key) -> bool:
            if target_fn is not None:
                return key == target_fn
            ch = getattr(key, "char", None)
            vk = getattr(key, "vk", None)
            t = self.combo.key
            if ch and (ch.lower() == t or (t.isalpha() and ch == chr(ord(t) & 0x1F))):
                return True
            return vk in (ord(t.upper()), ord(t))  # Windows VK veya X11 keysym

        def on_press(key):
            mod = modmap.get(key)
            if mod:
                self._held.add(mod)
            elif self._held == set(self.combo.modifiers) and matches(key):
                # Overlay açılırken bırakma olayları kaçabilir; takılı kalmasın
                self._held.clear()
                self._fire()

        def on_release(key):
            mod = modmap.get(key)
            if mod:
                self._held.discard(mod)

        try:
            self._listener = keyboard.Listener(on_press=on_press, on_release=on_release)
            self._listener.start()
            self._listener.wait()
        except Exception as exc:
            raise HotkeyError(t("hotkey.listener_failed", error=exc)) from exc

    def stop(self) -> None:
        if self._listener is not None:
            self._listener.stop()


def create_hotkey(combo: str | Combo, callback: Callable[[], None]):
    combo = parse_combo(combo) if isinstance(combo, str) else combo
    if sys.platform == "win32":
        return WindowsHotkey(combo, callback)
    if is_wayland():
        from trigger import SocketTrigger  # döngüsel içe aktarmayı önlemek için burada

        return SocketTrigger(combo, callback)
    return PynputHotkey(combo, callback)
