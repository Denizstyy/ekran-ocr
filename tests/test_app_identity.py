import configparser
import shlex

import app_identity
from app_identity import (
    APP_ID,
    desktop_entry,
    grant_screenshot_permission,
    install_desktop_file,
    remove_desktop_file,
    revoke_screenshot_permission,
)


def test_app_id_is_reverse_dns():
    assert APP_ID == "io.github.denizstyy.EkranOCR"


def test_desktop_entry_is_valid_and_launches_main():
    text = desktop_entry(python="/home/a b/.venv/bin/python", script="/home/a b/main.py")
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    cp.read_string(text)
    entry = cp["Desktop Entry"]
    assert entry["Type"] == "Application"
    assert entry["Name"] == "Ekran OCR"
    # Desktop Entry Exec tırnaklama kuralı shlex ile uyumlu (çift tırnak)
    assert shlex.split(entry["Exec"]) == ["/home/a b/.venv/bin/python", "/home/a b/main.py"]


def test_install_and_remove_desktop_file(tmp_path):
    path = install_desktop_file(tmp_path)
    assert path == tmp_path / f"{APP_ID}.desktop"
    assert "[Desktop Entry]" in path.read_text()
    remove_desktop_file(tmp_path)
    assert not path.exists()
    remove_desktop_file(tmp_path)  # ikinci kez silmek hata vermez


class FakeStore:
    def __init__(self):
        self.calls = []

    def __call__(self, method, args):
        self.calls.append((method, args))


def test_grant_sets_screenshot_permission_for_our_app():
    store = FakeStore()
    grant_screenshot_permission(call=store)
    assert store.calls == [("SetPermission", ("screenshot", True, "screenshot", APP_ID, ["yes"]))]


def test_revoke_deletes_only_our_permission():
    store = FakeStore()
    revoke_screenshot_permission(call=store)
    assert store.calls == [("DeletePermission", ("screenshot", "screenshot", APP_ID))]


def test_revoke_ignores_missing_entry():
    def missing(method, args):
        raise app_identity.PermissionNotFound()

    revoke_screenshot_permission(call=missing)  # hata fırlatmaz
