"""OCR motoru: Tesseract (pytesseract üzerinden).

Tesseract programının sisteme ayrıca kurulmuş olması gerekir (README'ye bakın).
Windows'ta PATH'te değilse standart kurulum konumları ve TESSERACT_CMD ortam
değişkeni otomatik denenir.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from PIL import Image

from i18n import t

try:
    import pytesseract
except ImportError:
    pytesseract = None

DEFAULT_LANG = "tur+eng"
# --oem 1: LSTM motoru; preserve_interword_spaces: sütunlu metinde boşlukları koru
BASE_CONFIG = "--oem 1 -c preserve_interword_spaces=1"

_WINDOWS_CANDIDATES = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe"),
]


class OCRError(RuntimeError):
    """Kullanıcıya gösterilebilir, anlaşılır OCR hatası."""


def _configure_tesseract_cmd() -> None:
    env_cmd = os.environ.get("TESSERACT_CMD")
    if env_cmd:
        pytesseract.pytesseract.tesseract_cmd = env_cmd
        return
    if shutil.which("tesseract"):
        return
    if sys.platform == "win32":
        for candidate in _WINDOWS_CANDIDATES:
            if Path(candidate).is_file():
                pytesseract.pytesseract.tesseract_cmd = candidate
                return


def _ensure_ready() -> None:
    if pytesseract is None:
        raise OCRError(t("ocr.no_pytesseract"))
    _configure_tesseract_cmd()
    try:
        pytesseract.get_tesseract_version()
    except pytesseract.TesseractNotFoundError:
        raise OCRError(t("ocr.not_found")) from None


def resolve_languages(lang: str) -> str:
    """İstenen dillerden kurulu olanları döndürür; hiçbiri yoksa hata verir."""
    _ensure_ready()
    requested = [code for code in lang.split("+") if code]
    available = set(pytesseract.get_languages(config=""))
    usable = [code for code in requested if code in available]
    missing = [code for code in requested if code not in available]
    if not usable:
        raise OCRError(t("ocr.lang_missing", langs=", ".join(missing)))
    if missing:
        print(t("ocr.lang_skipped", langs=", ".join(missing)), file=sys.stderr)
    return "+".join(usable)


def extract_text(image: Image.Image, lang: str = DEFAULT_LANG, psm: int = 3) -> str:
    """Ön işlenmiş görüntüden ham metni çıkarır.

    psm: 3 = otomatik sayfa düzeni (çok sütun/paragraf), 6 = tek düz blok,
         7 = tek satır. Küçük seçimlerde 6 daha iyi sonuç verebilir.
    """
    langs = resolve_languages(lang)
    config = f"{BASE_CONFIG} --psm {psm}"
    try:
        return pytesseract.image_to_string(image, lang=langs, config=config)
    except pytesseract.TesseractError as exc:
        raise OCRError(t("ocr.tesseract_error", error=exc)) from exc
