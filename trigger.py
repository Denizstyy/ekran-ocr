"""Wayland'de global kısayolun yerine geçen Unix soket tetiği.

Wayland, uygulamaların tüm klavyeyi dinlemesine izin vermez. Bunun yerine masaüstünün
kendi kısayolu (GNOME: Ayarlar > Klavye > Özel Kısayollar) `main.py --trigger` komutunu
çalıştırır; bu komut çalışan tepsi uygulamasının soketine "capture" yazar.

SocketTrigger, hotkey.create_hotkey'in döndürdüğü diğer sınıflarla aynı arayüze sahiptir
(start / stop / combo), böylece tepsi uygulaması farkı bilmez.
"""

from __future__ import annotations

import os
import socket
import stat
import sys
import threading
from pathlib import Path
from typing import Callable

from hotkey import Combo, HotkeyError, _BaseHotkey
from i18n import t

MESSAGE = b"capture"
_POLL_S = 0.5  # stop() isteğinin fark edilme süresi


class AlreadyRunning(HotkeyError):
    """Başka bir Ekran OCR kopyası soketi dinliyor."""


def socket_path() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    if runtime:
        return Path(runtime) / "ekran-ocr.sock"
    return Path(f"/tmp/ekran-ocr-{os.getuid()}.sock")


def send_trigger(path: Path | None = None, timeout: float = 1.0) -> bool:
    """Çalışan uygulamaya yakalama isteği gönderir. Dinleyen yoksa False."""
    path = path or socket_path()
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as c:
            c.settimeout(timeout)
            c.connect(str(path))
            c.sendall(MESSAGE + b"\n")
        return True
    except OSError:
        return False


def _is_listening(path: Path) -> bool:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as c:
            c.settimeout(0.5)
            c.connect(str(path))
        return True
    except OSError:
        return False


class SocketTrigger(_BaseHotkey):
    def __init__(self, combo: Combo, callback: Callable[[], None], path: Path | None = None):
        super().__init__(combo, callback)
        self.path = path or socket_path()
        self._server: socket.socket | None = None
        self._inode: int | None = None
        self._stopping = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._remove_stale()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            old_umask = os.umask(0o177)  # soket yalnızca kullanıcıya açık (0600)
            try:
                server.bind(str(self.path))
            finally:
                os.umask(old_umask)
            server.listen(4)
            server.settimeout(_POLL_S)
        except OSError as exc:
            server.close()
            raise HotkeyError(t("trigger.bind_failed", error=exc)) from exc
        self._server = server
        self._inode = self.path.stat().st_ino
        self._thread = threading.Thread(target=self._run, name="socket-trigger", daemon=True)
        self._thread.start()

    def _remove_stale(self) -> None:
        try:
            st = self.path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISSOCK(st.st_mode):  # soket değilse dokunma
            raise HotkeyError(t("trigger.bind_failed", error=f"{self.path} exists"))
        if _is_listening(self.path):
            raise AlreadyRunning(t("trigger.already_running"))
        self.path.unlink()  # önceki çökmeden kalan bayat soket

    def _run(self) -> None:
        server = self._server
        while not self._stopping.is_set():
            try:
                conn, _ = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break  # soket kapatıldı
            with conn:
                conn.settimeout(1.0)
                try:
                    data = conn.recv(64)
                except OSError:
                    continue
            if data.strip() == MESSAGE:
                self._fire()

    def stop(self) -> None:
        self._stopping.set()
        if self._server is not None:
            self._server.close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2)
        try:
            # Yalnızca kendi oluşturduğumuz dosyayı sil (yeni bir kopyanınkini değil)
            if self._inode is not None and self.path.stat().st_ino == self._inode:
                self.path.unlink()
        except FileNotFoundError:
            pass
        self._inode = None
