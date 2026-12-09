"""Tam ekran seçim overlay'i (tkinter).

İki çalışma modu vardır:
  * Dondurulmuş (varsayılan): Önce ekranın görüntüsü alınır, karartılarak tam ekran
    gösterilir. Her platformda "yarı saydam" görünüm verir, overlay yakalamaya karışmaz.
  * Canlı: Gerçekten yarı saydam (-alpha) bir pencere açılır, arkadaki canlı ekran görünür.
    Linux'ta saydamlık için çalışan bir compositor gerekir; yoksa pencere opak siyah görünür.

Kullanım:
    region = RegionSelector(screen, background=snapshot).select()   # Region veya None
"""

from __future__ import annotations

import tkinter as tk

from PIL import Image, ImageEnhance, ImageTk

from capture import Region

MIN_SIZE = 4  # Bundan küçük seçimler yanlış tıklama sayılır
SELECTION_COLOR = "#00A2FF"
DIM_FACTOR = 0.45  # Dondurulmuş modda arka planın parlaklığı (1.0 = orijinal)
LIVE_ALPHA = 0.30  # Canlı modda pencere opaklığı


class RegionSelector:
    def __init__(self, screen: Region, background: Image.Image | None = None):
        self.screen = screen
        self.background = background
        self._start: tuple[int, int] | None = None
        self._rect_id: int | None = None
        self._label_id: int | None = None
        self._label_bg_id: int | None = None
        self._result: Region | None = None

        self.root = tk.Tk()
        self.root.title("Bölge seç")
        self.root.overrideredirect(True)  # Çerçevesiz, tüm monitörleri kaplayabilsin
        # Not: negatif konumlar için "+-1920" biçimi gerekir; "-1920" sağ kenara göre olurdu
        self.root.geometry(f"{screen.width}x{screen.height}+{screen.left}+{screen.top}")
        self.root.attributes("-topmost", True)

        self.canvas = tk.Canvas(
            self.root,
            width=screen.width,
            height=screen.height,
            highlightthickness=0,
            cursor="crosshair",
            bg="black",
        )
        self.canvas.pack(fill="both", expand=True)

        if background is not None:
            # Görüntüyü pencere boyutuna getir (Retina vb. farkları için), sonra karart
            shown = background
            if shown.size != (screen.width, screen.height):
                shown = shown.resize((screen.width, screen.height), Image.Resampling.BILINEAR)
            dimmed = ImageEnhance.Brightness(shown).enhance(DIM_FACTOR)
            self._photo = ImageTk.PhotoImage(dimmed)  # referans tutulmalı, yoksa GC siler
            self.canvas.create_image(0, 0, anchor="nw", image=self._photo)
        else:
            self.root.attributes("-alpha", LIVE_ALPHA)

        self._draw_hint()

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<ButtonPress-3>", lambda _e: self._cancel())  # sağ tık = iptal
        self.root.bind("<Escape>", lambda _e: self._cancel())

        # overrideredirect pencereler bazı Linux WM'lerinde odak almaz; zorla
        self.root.after(50, self._grab_focus)

    # ------------------------------------------------------------------ public
    def select(self) -> Region | None:
        """Overlay'i gösterir, kullanıcı seçimi bitirene/iptal edene kadar bekler."""
        self.root.mainloop()
        return self._result

    # ----------------------------------------------------------------- helpers
    def _grab_focus(self) -> None:
        self.root.lift()
        self.root.focus_force()
        self.canvas.focus_set()

    def _draw_hint(self) -> None:
        self.canvas.create_text(
            self.screen.width // 2,
            40,
            text="Sürükleyerek alan seçin  •  Esc / sağ tık: iptal",
            fill="white",
            font=("Segoe UI", 14, "bold"),
            tags="hint",
        )

    def _on_press(self, event: tk.Event) -> None:
        self.canvas.delete("hint")
        self._start = (event.x, event.y)
        if self._rect_id is None:
            self._rect_id = self.canvas.create_rectangle(
                event.x, event.y, event.x, event.y, outline=SELECTION_COLOR, width=2
            )
            self._label_bg_id = self.canvas.create_rectangle(0, 0, 0, 0, fill="black", outline="")
            self._label_id = self.canvas.create_text(
                0, 0, anchor="nw", fill="white", font=("Consolas", 10)
            )
        else:
            self.canvas.coords(self._rect_id, event.x, event.y, event.x, event.y)

    def _on_drag(self, event: tk.Event) -> None:
        if self._start is None:
            return
        x0, y0 = self._start
        x1 = min(max(event.x, 0), self.screen.width)
        y1 = min(max(event.y, 0), self.screen.height)
        self.canvas.coords(self._rect_id, x0, y0, x1, y1)

        w, h = abs(x1 - x0), abs(y1 - y0)
        lx, ly = min(x0, x1), min(y0, y1) - 20
        if ly < 0:  # ekranın üstündeyse etiketi seçimin içine al
            ly = min(y0, y1) + 4
        self.canvas.itemconfigure(self._label_id, text=f" {w} × {h} ")
        self.canvas.coords(self._label_id, lx, ly)
        bx0, by0, bx1, by1 = self.canvas.bbox(self._label_id)
        self.canvas.coords(self._label_bg_id, bx0, by0, bx1, by1)
        self.canvas.tag_raise(self._label_id)

    def _on_release(self, event: tk.Event) -> None:
        if self._start is None:
            return
        x0, y0 = self._start
        local = Region.from_points(x0, y0, event.x, event.y)
        self._start = None

        if local.width < MIN_SIZE or local.height < MIN_SIZE:
            # Çok küçük seçim: kullanıcı tekrar denesin
            self.canvas.coords(self._rect_id, 0, 0, 0, 0)
            self.canvas.coords(self._label_bg_id, 0, 0, 0, 0)
            self.canvas.itemconfigure(self._label_id, text="")
            return

        # Pencere koordinatlarını mutlak (sanal ekran) koordinatlara çevir
        absolute = Region(
            local.left + self.screen.left, local.top + self.screen.top, local.width, local.height
        ).clamp_to(self.screen)
        self._finish(absolute)

    def _cancel(self) -> None:
        self._finish(None)

    def _finish(self, result: Region | None) -> None:
        self._result = result
        self.root.withdraw()
        self.root.update()  # pencerenin ekrandan gerçekten kalkmasını sağla
        self.root.quit()
        self.root.destroy()
