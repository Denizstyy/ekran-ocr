"""İşlem sonunda sağ altta beliren küçük, kendiliğinden kapanan durum penceresi.

Ek bağımlılık gerektirmemesi ve her platformda aynı davranması için tkinter ile yazıldı.
Tıklayınca kapanır; fare üzerindeyken otomatik kapanma durur.
"""

from __future__ import annotations

import tkinter as tk

from clipboard import copy_with_tk

STYLES = {
    "success": ("✓", "#2E9E5B"),
    "warning": ("!", "#D99A1E"),
    "error": ("✕", "#D64545"),
}
BG = "#1F2329"
FG = "#E8EAED"
MUTED = "#9AA0A6"
WIDTH = 360
MARGIN = 24
PREVIEW_CHARS = 180


def _preview(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= PREVIEW_CHARS else flat[: PREVIEW_CHARS - 1] + "…"


def show_status(
    title: str,
    message: str,
    kind: str = "success",
    preview: str | None = None,
    timeout_ms: int = 4000,
    tk_clipboard_text: str | None = None,
    interrupt=None,
) -> bool:
    """Durum penceresini gösterir ve kapanana kadar bekler.

    tk_clipboard_text verilirse metin bu pencerenin Tk örneğiyle panoya kopyalanır
    (pyperclip çalışmadığında yedek yol). Kopyalama başarılıysa True döner.
    interrupt (threading.Event) set edilirse pencere hemen kapanır; tepsi modunda
    yeni bir yakalama başlarken eski bildirimi kapatmak için kullanılır.
    """
    root = tk.Tk()
    root.withdraw()

    copied = False
    if tk_clipboard_text is not None:
        try:
            copy_with_tk(root, tk_clipboard_text)
            copied = True
        except tk.TclError:
            kind, title = "error", "Panoya kopyalanamadı"
            message = "Metni aşağıdan görebilir ya da konsol çıktısından alabilirsiniz."

    icon, accent = STYLES.get(kind, STYLES["success"])

    root.overrideredirect(True)
    root.attributes("-topmost", True)
    root.configure(bg=accent)  # 1 px'lik renkli kenarlık gibi görünür

    body = tk.Frame(root, bg=BG, padx=14, pady=12)
    body.pack(fill="both", expand=True, padx=(4, 1), pady=1)

    header = tk.Frame(body, bg=BG)
    header.pack(fill="x")
    tk.Label(header, text=icon, fg=accent, bg=BG, font=("Segoe UI", 14, "bold")).pack(side="left")
    tk.Label(header, text=title, fg=FG, bg=BG, font=("Segoe UI", 11, "bold")).pack(side="left", padx=(8, 0))

    tk.Label(
        body, text=message, fg=FG, bg=BG, font=("Segoe UI", 9),
        justify="left", anchor="w", wraplength=WIDTH - 40,
    ).pack(fill="x", pady=(6, 0))

    if preview:
        tk.Label(
            body, text=_preview(preview), fg=MUTED, bg=BG, font=("Segoe UI", 9, "italic"),
            justify="left", anchor="w", wraplength=WIDTH - 40,
        ).pack(fill="x", pady=(6, 0))

    # Konum: ana ekranın sağ alt köşesi
    root.update_idletasks()
    height = root.winfo_reqheight()
    x = root.winfo_screenwidth() - WIDTH - MARGIN
    y = root.winfo_screenheight() - height - MARGIN - 40  # görev çubuğu payı
    root.geometry(f"{WIDTH}x{height}+{x}+{y}")
    root.deiconify()

    # Otomatik kapanma; fare üstündeyken duraklat
    state = {"job": None}

    def close(_event=None):
        if state.get("closed"):
            return
        state["closed"] = True
        root.destroy()

    def pause(_event=None):
        if state["job"] is not None:
            root.after_cancel(state["job"])
            state["job"] = None

    def schedule(_event=None):
        pause()  # alt widget'lar arası geçişte biriken zamanlayıcıları önle
        state["job"] = root.after(timeout_ms, close)

    # Kök pencereye yapılan bağlamalar tüm alt widget'lara da uygulanır (bindtags)
    root.bind("<Enter>", pause)
    root.bind("<Leave>", schedule)
    root.bind("<Button-1>", close)
    root.bind("<Escape>", close)
    schedule()

    if interrupt is not None:
        def poll():
            if interrupt.is_set():
                close()
            elif not state.get("closed"):
                root.after(100, poll)

        poll()

    root.mainloop()
    return copied
