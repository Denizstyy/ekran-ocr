# Screen OCR Text Extractor

[Türkçe](README.md) · **English** · [Website](https://ekran-ocr.vercel.app/en)

Runs quietly in the system tray. Press **Ctrl+Shift+X**, drag over any part of the screen, and the text in it (Turkish + English) is read, cleaned up, copied to the clipboard and confirmed with a small notification. The last 5 results can be copied again from the tray menu.

## Structure

```
ekran-ocr/
├── main.py           # Entry point: tray mode (default) or --once
├── i18n.py           # Interface strings (Türkçe / English)
├── tray_app.py       # pystray icon/menu, history, worker thread
├── hotkey.py         # Global hotkey (Windows: RegisterHotKey, Linux: pynput)
├── pipeline.py       # Capture -> OCR -> clean -> copy to clipboard
├── capture.py        # Screen capture with mss, Region, DPI awareness
├── overlay.py        # Full-screen tkinter selection overlay
├── preprocess.py     # Greyscale, dark-theme inversion, upscaling, contrast, sharpening
├── ocr.py            # Tesseract (pytesseract) integration
├── text_cleaner.py   # Whitespace / broken line-break cleanup
├── clipboard.py      # pyperclip with a tkinter fallback
├── status_window.py  # Self-closing status window in the bottom-right corner
├── site/             # Project website (Vercel)
└── requirements.txt
```

## Installation

### 1. Tesseract

- **Windows:** Download the UB Mannheim Tesseract installer (github.com/UB-Mannheim/tesseract/wiki).
  During setup, tick **Additional language data → Turkish** if you want Turkish OCR. The default
  location (`C:\Program Files\Tesseract-OCR`) is found automatically. If you installed it elsewhere,
  set the `TESSERACT_CMD` environment variable to the path of `tesseract.exe`.
- **Linux (Debian/Ubuntu):**
  ```bash
  sudo apt install tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng \
                   python3-tk xclip python3-gi gir1.2-ayatanaappindicator3-0.1
  ```

### 2. Python packages

```bash
python -m venv .venv                          # Linux: python3 -m venv --system-site-packages .venv
.venv\Scripts\activate                        # Linux: source .venv/bin/activate
pip install -r requirements.txt
```

On Linux, `--system-site-packages` lets the venv see the apt-installed `python3-gi` package, which the pystray menu needs.

## Usage

```bash
python main.py                       # tray mode (no console on Windows: pythonw main.py)
python main.py --ui-lang en          # English interface (default: system language)
python main.py --hotkey ctrl+alt+t   # different hotkey
python main.py --once                # one-shot: select -> copy -> exit
python main.py --once --debug-dir debug   # save raw and preprocessed images
```

**Tray menu:** Select Area and Copy Text · Recent copies (last 5) · OCR language: TR+EN / EN · Interface language: Türkçe / English · Quit
On Windows, left-clicking the icon also starts a selection.

**Selection screen:** left-click and drag to select · `Esc` / right-click to cancel.

**Interface language:** Menus, notifications and error messages are available in Turkish and English. The app starts in Turkish on Turkish systems and in English everywhere else; switch it from the tray menu or with `--ui-lang`. This is separate from the OCR language.

**Tips:**
- For a single line or a small area, `--psm 7` or `--psm 6` can give better results.
- When copying code, tables or lists, `--keep-lines` stops lines from being joined.
- For English-only text, `--lang eng` (or *OCR language: EN* in the tray menu) avoids Turkish-character misreads.

## Platform notes

- **Windows:** DPI scaling and multiple monitors are supported. If another program already uses the hotkey, a notification appears; pick another one with `--hotkey`.
- **Linux:** Requires an X11 session. On Wayland, neither screen capture nor the global hotkey works; choose the "Xorg" session at the login screen. On GNOME, the tray icon needs the "AppIndicator" extension.
- **macOS:** Tray mode is not supported (tkinter main-thread limitation). `--once` mode may work.
