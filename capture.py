"""Ekran yakalama modülü.

Görevleri:
  * Windows'ta DPI farkındalığını açmak (ölçeklenmiş ekranlarda koordinat kaymasını önler)
  * Tüm monitörleri kapsayan "sanal ekranın" sınırlarını bulmak
  * Bir bölgeyi canlı olarak ya da önceden alınmış (dondurulmuş) görüntüden kırpıp
    PIL.Image olarak bellekte döndürmek

Bu modülde arayüz kodu yoktur; overlay.py'den bağımsız olarak test edilebilir.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass

from PIL import Image

from i18n import t
from platform_info import is_wayland

try:
    import mss
except ImportError:  # requirements.txt kurulmamışsa anlaşılır hata ver
    mss = None


class CaptureError(RuntimeError):
    """Ekran görüntüsü alınamadı (ör. Wayland portalı izin vermedi)."""


def _require_mss() -> None:
    if mss is None:
        raise RuntimeError(t("capture.no_mss"))


@dataclass(frozen=True)
class Region:
    """Ekrandaki dikdörtgen alan, mutlak (sanal ekran) piksel koordinatlarında."""

    left: int
    top: int
    width: int
    height: int

    @classmethod
    def from_points(cls, x1: int, y1: int, x2: int, y2: int) -> "Region":
        """İki köşe noktasından bölge üretir; sürükleme yönü önemli değildir."""
        left, right = sorted((int(x1), int(x2)))
        top, bottom = sorted((int(y1), int(y2)))
        return cls(left, top, right - left, bottom - top)

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def is_empty(self) -> bool:
        return self.width <= 0 or self.height <= 0

    def as_mss(self) -> dict:
        return {"left": self.left, "top": self.top, "width": self.width, "height": self.height}

    def clamp_to(self, bounds: "Region") -> "Region":
        """Bölgeyi verilen sınırların (ör. sanal ekran) içine kırpar."""
        left = max(self.left, bounds.left)
        top = max(self.top, bounds.top)
        right = min(self.right, bounds.right)
        bottom = min(self.bottom, bounds.bottom)
        return Region(left, top, max(0, right - left), max(0, bottom - top))

    def __str__(self) -> str:
        return f"{self.width}x{self.height} @ ({self.left}, {self.top})"


def enable_dpi_awareness() -> None:
    """Windows'ta %125/%150 gibi ölçeklemelerde tkinter ve mss'in aynı piksel
    koordinatlarını kullanmasını sağlar. Tk penceresi açılmadan ÖNCE çağrılmalıdır.
    Diğer platformlarda hiçbir şey yapmaz."""
    if sys.platform != "win32":
        return
    import ctypes

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Per-monitor DPI aware (Win 8.1+)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()  # Eski Windows sürümleri
        except (AttributeError, OSError):
            pass


def get_virtual_screen() -> Region:
    """Tüm monitörleri kapsayan sanal ekranın sınırları (sol monitörde left negatif olabilir)."""
    _require_mss()
    with mss.mss() as sct:
        m = sct.monitors[0]  # 0 = tüm monitörlerin birleşimi
        return Region(m["left"], m["top"], m["width"], m["height"])


def grab_region(region: Region) -> Image.Image:
    """Ekranın verilen bölgesini canlı olarak yakalar ve RGB PIL.Image döndürür."""
    _require_mss()
    if region.is_empty:
        raise ValueError(t("capture.empty_region", region=region))
    with mss.mss() as sct:
        shot = sct.grab(region.as_mss())
        # mss ham veriyi BGRA verir; PIL'e RGB olarak çeviriyoruz
        return Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")


def grab_virtual_screen() -> tuple[Image.Image, Region]:
    """Tüm sanal ekranın anlık görüntüsü ve sınırları.

    Wayland'de görüntü portal'dan gelir; piksel boyutu mantıksal ekran boyutundan
    farklı olabilir (ölçekleme), crop_from_snapshot bu oranı uygular."""
    if is_wayland():
        from wayland_capture import grab_screen_portal, logical_screen

        return grab_screen_portal(), logical_screen()
    screen = get_virtual_screen()
    return grab_region(screen), screen


def crop_from_snapshot(snapshot: Image.Image, snapshot_origin: Region, region: Region) -> Image.Image:
    """Dondurulmuş tam ekran görüntüsünden mutlak koordinatlı bölgeyi kırpar.

    snapshot_origin, snapshot'ın ekrandaki konumudur (genelde get_virtual_screen()).
    Görüntü piksel boyutu ile ekran koordinatları farklıysa (ör. macOS Retina'da 2x)
    oran otomatik uygulanır. Dönen görüntü bağımsız bir kopyadır."""
    r = region.clamp_to(snapshot_origin)
    if r.is_empty:
        raise ValueError(t("capture.off_screen", region=region))
    sx = snapshot.width / snapshot_origin.width
    sy = snapshot.height / snapshot_origin.height
    box = (
        round((r.left - snapshot_origin.left) * sx),
        round((r.top - snapshot_origin.top) * sy),
        round((r.right - snapshot_origin.left) * sx),
        round((r.bottom - snapshot_origin.top) * sy),
    )
    return snapshot.crop(box).copy()
