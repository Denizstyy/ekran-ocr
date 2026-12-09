from platform_info import is_gnome, is_wayland


def test_wayland_display_means_wayland():
    assert is_wayland({"WAYLAND_DISPLAY": "wayland-0"}, platform="linux")


def test_session_type_wayland():
    assert is_wayland({"XDG_SESSION_TYPE": "wayland"}, platform="linux")


def test_x11_session_is_not_wayland():
    assert not is_wayland({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, platform="linux")


def test_windows_never_wayland():
    assert not is_wayland({"WAYLAND_DISPLAY": "wayland-0"}, platform="win32")


def test_gnome_detection_handles_ubuntu_prefix():
    assert is_gnome({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})
    assert not is_gnome({"XDG_CURRENT_DESKTOP": "KDE"})
    assert not is_gnome({})
