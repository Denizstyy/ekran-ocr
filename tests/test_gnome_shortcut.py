import ast
import shlex

from gnome_shortcut import (
    KEY_PATH,
    combo_to_gnome_binding,
    format_path_list,
    install,
    is_installed,
    parse_path_list,
    trigger_command,
    uninstall,
)
from hotkey import parse_combo

LIST_SCHEMA = "org.gnome.settings-daemon.plugins.media-keys"
ITEM_SCHEMA = f"org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{KEY_PATH}"


class FakeGsettings:
    """gsettings CLI'nin get/set/reset-recursively alt kümesi."""

    def __init__(self, paths):
        self.store = {(LIST_SCHEMA, "custom-keybindings"): format_path_list(paths) if paths else "@as []"}
        self.reset = []

    def __call__(self, args):
        assert args[0] == "gsettings"
        cmd, schema = args[1], args[2]
        if cmd == "get":
            return self.store.get((schema, args[3]), "''") + "\n"
        if cmd == "set":
            self.store[(schema, args[3])] = args[4]
            return ""
        if cmd == "reset-recursively":
            self.reset.append(schema)
            for k in [k for k in self.store if k[0] == schema]:
                del self.store[k]
            return ""
        raise AssertionError(args)

    @property
    def paths(self):
        return parse_path_list(self.store[(LIST_SCHEMA, "custom-keybindings")])


def _val(g, key):
    """gsettings'e yazılan GVariant metin değerini Python string'ine çevirir."""
    return ast.literal_eval(g.store[(ITEM_SCHEMA, key)])


def test_binding_ctrl_shift_x():
    assert combo_to_gnome_binding(parse_combo("ctrl+shift+x")) == "<Control><Shift>x"


def test_binding_super_alt_f5():
    assert combo_to_gnome_binding(parse_combo("win+alt+f5")) == "<Alt><Super>F5"


def test_parse_empty_lists():
    assert parse_path_list("@as []") == []
    assert parse_path_list("[]\n") == []


def test_roundtrip_path_list():
    paths = ["/x/custom0/", KEY_PATH]
    assert parse_path_list(format_path_list(paths)) == paths


def test_install_keeps_existing_shortcuts():
    g = FakeGsettings(["/x/custom0/"])
    install(parse_combo("ctrl+shift+x"), run=g)
    assert g.paths == ["/x/custom0/", KEY_PATH]
    assert _val(g, "name") == "Ekran OCR"
    assert _val(g, "binding") == "<Control><Shift>x"
    assert shlex.split(_val(g, "command"))[-1] == "--trigger"
    assert is_installed(run=g)


def test_install_into_empty_list():
    g = FakeGsettings([])
    install(parse_combo("ctrl+shift+x"), run=g)
    assert g.paths == [KEY_PATH]


def test_install_twice_no_duplicate():
    g = FakeGsettings(["/x/custom0/"])
    install(parse_combo("ctrl+shift+x"), run=g)
    install(parse_combo("ctrl+alt+t"), run=g)
    assert g.paths.count(KEY_PATH) == 1
    assert _val(g, "binding") == "<Control><Alt>t"


def test_uninstall_removes_only_ours():
    g = FakeGsettings(["/x/custom0/", KEY_PATH])
    uninstall(run=g)
    assert g.paths == ["/x/custom0/"]
    assert ITEM_SCHEMA in g.reset
    assert not is_installed(run=g)


def test_command_quotes_paths_with_spaces():
    cmd = trigger_command("/home/a b/.venv/bin/python", "/home/a b/ekran ocr/main.py")
    assert shlex.split(cmd) == ["/home/a b/.venv/bin/python", "/home/a b/ekran ocr/main.py", "--trigger"]


def test_values_with_quotes_are_escaped():
    g = FakeGsettings([])
    install(parse_combo("ctrl+shift+x"), run=g, command="/home/o'neil/py main.py --trigger")
    assert _val(g, "command") == "/home/o'neil/py main.py --trigger"


def test_default_command_points_to_main_py():
    assert shlex.split(trigger_command())[1].endswith("main.py")
