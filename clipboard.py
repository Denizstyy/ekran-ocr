"""Sistem panosuna kopyalama.

Önce pyperclip denenir (Windows'ta yerel API; Linux'ta xclip/xsel/wl-copy gerekir).
Olmazsa tkinter panosuna düşülür. Not: Linux/X11'de tkinter panosu program kapanınca
kaybolabilir; bu yüzden durum penceresi açık kaldığı sürece Tk sahipliği korunur.
"""

from __future__ import annotations

try:
    import pyperclip
except ImportError:
    pyperclip = None


def copy_with_pyperclip(text: str) -> bool:
    """Başarılıysa True; pyperclip yoksa ya da sistem aracı eksikse False."""
    if pyperclip is None:
        return False
    try:
        pyperclip.copy(text)
        return True
    except pyperclip.PyperclipException:
        return False


def copy_with_tk(root, text: str) -> None:
    """Açık bir Tk kök penceresi üzerinden panoya yazar."""
    root.clipboard_clear()
    root.clipboard_append(text)
    root.update()  # Pano sahipliğinin işletim sistemine iletilmesi için
