"""OCR çıktısını temizleme.

- Tesseract'ın eklediği form feed (\\f) ve görünmez karakterleri atar
- Satır içi fazla boşlukları tekilleştirir
- Paragraf içinde bölünmüş satırları birleştirir ("kelime-\\ndevamı" -> "kelimedevamı")
- Paragraf aralarını (boş satır) tek boş satıra indirir
"""

from __future__ import annotations

import re
import unicodedata

_SENTENCE_END = tuple(".!?:;…\"'”)»")
_LIST_START = re.compile(r"^(\s*[-•*▪◦·]|\s*\d+[.)]\s|\s*[a-zçğıöşü][.)]\s)", re.IGNORECASE)
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍﻿­"), None)

# OCR'ın sık karıştırdığı tipografik işaretleri düz karşılıklarına çevir
_TYPO_MAP = str.maketrans({"“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", " ": " "})


def _normalize_line(line: str) -> str:
    line = line.translate(_INVISIBLE).translate(_TYPO_MAP)
    line = re.sub(r"[ \t]+", " ", line)
    return line.strip()


def _should_join(prev: str, nxt: str) -> bool:
    """İki satır aynı cümlenin parçası mı?"""
    if not prev or not nxt:
        return False
    if _LIST_START.match(nxt):
        return False
    if prev.endswith(_SENTENCE_END):
        return False
    first = nxt[0]
    # Küçük harfle (Türkçe dahil) veya rakam/parantezle devam ediyorsa birleştir
    return first.islower() or first.isdigit() or first in ",.)]"


def clean_text(raw: str, join_lines: bool = True) -> str:
    text = unicodedata.normalize("NFC", raw).replace("\f", "\n").replace("\r\n", "\n")
    lines = [_normalize_line(l) for l in text.split("\n")]

    paragraphs: list[list[str]] = [[]]
    for line in lines:
        if line:
            paragraphs[-1].append(line)
        elif paragraphs[-1]:
            paragraphs.append([])

    out: list[str] = []
    for para in paragraphs:
        if not para:
            continue
        if not join_lines:
            out.append("\n".join(para))
            continue
        merged = [para[0]]
        for line in para[1:]:
            prev = merged[-1]
            # Satır sonu tirelemesi: "tekno-" + "loji" -> "teknoloji"
            if re.search(r"\w-$", prev) and line[0].islower():
                merged[-1] = prev[:-1] + line
            elif _should_join(prev, line):
                merged[-1] = f"{prev} {line}"
            else:
                merged.append(line)
        out.append("\n".join(merged))

    return "\n\n".join(out).strip()
