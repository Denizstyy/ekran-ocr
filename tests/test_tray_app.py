import sys
import types

import pytest

from hotkey import parse_combo
from trigger import SocketTrigger


class FakeIcon:
    def __init__(self, *args, **kwargs):
        self.ran = False

    def run(self):
        self.ran = True

    def stop(self):
        pass

    def update_menu(self):
        pass


@pytest.fixture
def tray_app(monkeypatch):
    fake = types.SimpleNamespace(
        Icon=FakeIcon,
        Menu=lambda *items: list(items),
        MenuItem=lambda *a, **k: None,
    )
    fake.Menu.SEPARATOR = None
    monkeypatch.setitem(sys.modules, "pystray", fake)
    import tray_app

    return tray_app


def test_second_copy_exits_instead_of_running(tmp_path, monkeypatch, tray_app):
    path = tmp_path / "eocr.sock"
    first = SocketTrigger(parse_combo("ctrl+shift+x"), lambda: None, path=path)
    first.start()
    try:
        monkeypatch.setattr(tray_app, "create_hotkey",
                            lambda combo, cb: SocketTrigger(combo, cb, path=path))
        app = tray_app.TrayApp(tray_app.Settings(notify=False))
        assert app.run() == 1
        assert app.icon.ran is False
        assert path.exists()  # ilk kopyanın soketi yerinde
    finally:
        first.stop()
