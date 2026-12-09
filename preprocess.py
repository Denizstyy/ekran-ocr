"""OCR öncesi görüntü ön işleme.

Ekran görüntüleri ~96 DPI'dır ve Tesseract ~300 DPI civarında en iyi sonucu verir.
Bu yüzden: gri tonlama -> (koyu temaysa) ters çevirme -> büyütme -> kontrast -> keskinlik -> kenar boşluğu.
İkili eşiklemeyi (siyah/beyaz) Tesseract kendi içinde (Otsu) yaptığı için burada yapmıyoruz.
"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image, ImageFilter, ImageOps, ImageStat

# Büyütmeden sonra bu piksel sayısını aşmayalım (bellek ve hız)
MAX_PIXELS = 25_000_000


@dataclass
class PreprocessOptions:
    scale: float = 2.0  # 1.0 = büyütme yok; çok küçük görüntülerde otomatik artırılır
    min_height: int = 60  # Tek satırlık dar seçimler için hedef minimum yükseklik
    invert_dark: bool = True  # Koyu arka plan (dark mode) algılanırsa ters çevir
    contrast_cutoff: float = 1.0  # autocontrast'ta iki uçtan kırpılacak yüzde
    sharpen: bool = True
    padding: int = 12  # Tesseract kenara yapışık metinde zorlanır


def is_dark_background(gray: Image.Image) -> bool:
    """Ortalama parlaklık yarının altındaysa arka planın koyu olduğunu varsayar."""
    return ImageStat.Stat(gray).mean[0] < 128


def compute_scale(size: tuple[int, int], opts: PreprocessOptions) -> float:
    w, h = size
    scale = max(opts.scale, opts.min_height / max(h, 1), 1.0)
    # Piksel sınırını aşmayacak şekilde kırp
    max_scale = (MAX_PIXELS / max(w * h, 1)) ** 0.5
    return max(1.0, min(scale, max_scale))


def preprocess(image: Image.Image, opts: PreprocessOptions | None = None) -> Image.Image:
    """OCR için hazırlanmış yeni bir 'L' (gri) görüntü döndürür; girdiyi değiştirmez."""
    opts = opts or PreprocessOptions()

    # Saydamlık varsa beyaz zemine oturt, sonra gri tonlamaya çevir
    if image.mode in ("RGBA", "LA", "P"):
        image = image.convert("RGBA")
        bg = Image.new("RGBA", image.size, "white")
        image = Image.alpha_composite(bg, image)
    gray = image.convert("L")

    if opts.invert_dark and is_dark_background(gray):
        gray = ImageOps.invert(gray)  # Tesseract koyu-yazı/açık-zemin bekler

    scale = compute_scale(gray.size, opts)
    if scale > 1.0:
        new_size = (round(gray.width * scale), round(gray.height * scale))
        gray = gray.resize(new_size, Image.Resampling.LANCZOS)

    gray = ImageOps.autocontrast(gray, cutoff=opts.contrast_cutoff)

    if opts.sharpen:
        gray = gray.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))

    if opts.padding > 0:
        gray = ImageOps.expand(gray, border=opts.padding, fill=255)

    return gray
