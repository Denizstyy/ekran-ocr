import socket
import sys
import threading

import pytest

import hotkey
from hotkey import HotkeyError, parse_combo
from trigger import SocketTrigger, send_trigger

COMBO = parse_combo("ctrl+shift+x")


@pytest.fixture
def sock_path(tmp_path):
    return tmp_path / "eocr.sock"


def _started(path, callback):
    trig = SocketTrigger(COMBO, callback, path=path)
    trig.start()
    return trig


def test_send_trigger_calls_callback(sock_path):
    ev = threading.Event()
    trig = _started(sock_path, ev.set)
    try:
        assert send_trigger(sock_path) is True
        assert ev.wait(2) is True
    finally:
        trig.stop()


def test_send_trigger_without_listener_returns_false(tmp_path):
    assert send_trigger(tmp_path / "yok.sock") is False


def test_stale_socket_file_is_replaced(sock_path):
    stale = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    stale.bind(str(sock_path))
    stale.close()  # dosya kalır, dinleyen yok (çökme sonrası durum)
    assert sock_path.exists()

    ev = threading.Event()
    trig = _started(sock_path, ev.set)
    try:
        assert send_trigger(sock_path) is True
        assert ev.wait(2) is True
    finally:
        trig.stop()


def test_second_instance_refused(sock_path):
    ev = threading.Event()
    first = _started(sock_path, ev.set)
    try:
        second = SocketTrigger(COMBO, lambda: None, path=sock_path)
        with pytest.raises(HotkeyError):
            second.start()
        assert send_trigger(sock_path) is True
        assert ev.wait(2) is True
    finally:
        first.stop()


def test_stop_removes_socket_file(sock_path):
    trig = _started(sock_path, lambda: None)
    assert sock_path.exists()
    trig.stop()
    assert not sock_path.exists()


def test_unknown_message_ignored(sock_path):
    ev = threading.Event()
    trig = _started(sock_path, ev.set)
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as c:
            c.connect(str(sock_path))
            c.sendall(b"hello\n")
        assert ev.wait(0.3) is False
    finally:
        trig.stop()


def test_create_hotkey_returns_socket_trigger_on_wayland(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(hotkey, "is_wayland", lambda: True)
    assert isinstance(hotkey.create_hotkey("ctrl+shift+x", lambda: None), SocketTrigger)


def test_create_hotkey_uses_pynput_on_x11(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(hotkey, "is_wayland", lambda: False)
    assert isinstance(hotkey.create_hotkey("ctrl+shift+x", lambda: None), hotkey.PynputHotkey)
