"""Oturum / masaüstü algılama (Wayland mı, GNOME mu?).

Ortam değişkenleri ve platform parametre olarak verilebilir; bu sayede testlerde
gerçek oturumdan bağımsız denenebilir. None verilirse os.environ / sys.platform kullanılır.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping


def is_wayland(env: Mapping[str, str] | None = None, platform: str | None = None) -> bool:
    """Linux'ta Wayland oturumunda mıyız? (XWayland altında çalışan Tk de True döner.)"""
    env = os.environ if env is None else env
    platform = sys.platform if platform is None else platform
    if not platform.startswith("linux"):
        return False
    return bool(env.get("WAYLAND_DISPLAY")) or env.get("XDG_SESSION_TYPE", "").lower() == "wayland"


def is_gnome(env: Mapping[str, str] | None = None) -> bool:
    """XDG_CURRENT_DESKTOP 'GNOME' içeriyor mu? (Ubuntu'da 'ubuntu:GNOME' biçimindedir.)"""
    env = os.environ if env is None else env
    desktops = env.get("XDG_CURRENT_DESKTOP", "").split(":")
    return any(d.strip().lower() == "gnome" for d in desktops)
