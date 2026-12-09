import importlib.util
import subprocess
import sys
import types

import pytest

if importlib.util.find_spec("tkinter") is None:  # python3-tk kurulu değilse seçim ekranını taklit et
    sys.modules.setdefault("overlay", types.SimpleNamespace(RegionSelector=None))

import main  # noqa: E402
from hotkey import parse_combo  # noqa: E402


@pytest.fixture
def calls(monkeypatch):
    rec = {"once": 0, "install": [], "uninstall": 0, "identity": []}

    def fake_once(args, s):
        rec["once"] += 1
        return 0

    monkeypatch.setattr(main, "run_once", fake_once)
    monkeypatch.setattr(main.gnome_shortcut, "install", lambda combo, **kw: rec["install"].append(combo))
    monkeypatch.setattr(main.gnome_shortcut, "uninstall", lambda **kw: rec.__setitem__("uninstall", rec["uninstall"] + 1))
    ident = main.app_identity
    monkeypatch.setattr(ident, "install_desktop_file", lambda *a, **k: rec["identity"].append("desktop+"))
    monkeypatch.setattr(ident, "remove_desktop_file", lambda *a, **k: rec["identity"].append("desktop-"))
    monkeypatch.setattr(ident, "grant_screenshot_permission", lambda *a, **k: rec["identity"].append("perm+"))
    monkeypatch.setattr(ident, "revoke_screenshot_permission", lambda *a, **k: rec["identity"].append("perm-"))
    return rec


def test_trigger_sends_and_exits_zero(monkeypatch, calls):
    monkeypatch.setattr(main, "send_trigger", lambda *a, **k: True)
    assert main.main(["--trigger"]) == 0
    assert calls["once"] == 0


def test_trigger_falls_back_to_once(monkeypatch, calls):
    monkeypatch.setattr(main, "send_trigger", lambda *a, **k: False)
    assert main.main(["--trigger"]) == 0
    assert calls["once"] == 1


def test_install_passes_hotkey(calls):
    assert main.main(["--install-gnome-shortcut", "--hotkey", "ctrl+alt+t"]) == 0
    assert calls["install"] == [parse_combo("ctrl+alt+t")]


def test_install_failure_returns_6(monkeypatch, calls):
    def boom(combo, **kw):
        raise FileNotFoundError("gsettings")

    monkeypatch.setattr(main.gnome_shortcut, "install", boom)
    assert main.main(["--install-gnome-shortcut"]) == 6


def test_uninstall_calls_module(calls):
    assert main.main(["--uninstall-gnome-shortcut"]) == 0
    assert calls["uninstall"] == 1


def test_uninstall_failure_returns_6(monkeypatch, calls):
    def boom(**kw):
        raise subprocess.CalledProcessError(1, ["gsettings"])

    monkeypatch.setattr(main.gnome_shortcut, "uninstall", boom)
    assert main.main(["--uninstall-gnome-shortcut"]) == 6


def test_install_also_sets_up_identity_and_permission(calls):
    assert main.main(["--install-gnome-shortcut"]) == 0
    assert calls["identity"] == ["desktop+", "perm+"]


def test_uninstall_also_revokes_permission(calls):
    assert main.main(["--uninstall-gnome-shortcut"]) == 0
    assert calls["identity"] == ["perm-", "desktop-"]


def test_install_permission_failure_returns_6(monkeypatch, calls):
    def boom(*a, **k):
        raise RuntimeError("D-Bus yok")

    monkeypatch.setattr(main.app_identity, "grant_screenshot_permission", boom)
    assert main.main(["--install-gnome-shortcut"]) == 6
