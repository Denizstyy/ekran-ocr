# Screen OCR Text Extractor

[Türkçe](README.md) · **English** · [Website](https://ekran-ocr.vercel.app/en)

Runs quietly in the system tray. Press **Ctrl+Shift+X**, drag over any part of the screen, and the text in it (Turkish + English) is read, cleaned up, copied to the clipboard and confirmed with a small notification. The last 5 results can be copied again from the tray menu.

## Structure

```
ekran-ocr/
├── main.py           # Entry point: tray mode (default) or --once
├── i18n.py           # Interface strings (Türkçe / English)
├── tray_app.py       # pystray icon/menu, history, worker thread
├── hotkey.py         # Global hotkey (Windows: RegisterHotKey, Linux X11: pynput, Wayland: trigger.py)
├── trigger.py        # Wayland: Unix socket poked by `--trigger`
├── gnome_shortcut.py # Wayland: installs/removes the GNOME custom shortcut
├── app_identity.py   # Wayland: fixed app identity and screenshot permission
├── wayland_capture.py# Wayland: screenshots through xdg-desktop-portal
├── platform_info.py  # Wayland / GNOME detection
├── pipeline.py       # Capture -> OCR -> clean -> copy to clipboard
├── capture.py        # Screen capture with mss, Region, DPI awareness
├── overlay.py        # Full-screen tkinter selection overlay
├── preprocess.py     # Greyscale, dark-theme inversion, upscaling, contrast, sharpening
├── ocr.py            # Tesseract (pytesseract) integration
├── text_cleaner.py   # Whitespace / broken line-break cleanup
├── clipboard.py      # pyperclip with a tkinter fallback
├── status_window.py  # Self-closing status window in the bottom-right corner
├── site/             # Project website (Vercel)
├── tests/            # pytest tests
├── requirements-dev.txt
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
                   python3-tk python3-pil.imagetk python3-evdev xclip wl-clipboard python3-gi gir1.2-ayatanaappindicator3-0.1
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
- **Linux (X11):** No extra setup. On GNOME, the tray icon needs the "AppIndicator" extension (bundled with Ubuntu).
- **Linux (Wayland, GNOME):** Wayland does not let apps listen to the whole keyboard or read the screen directly. Run this once:
  ```bash
  .venv/bin/python main.py --install-gnome-shortcut      # different shortcut: --hotkey ctrl+alt+t
  ```
  It adds a GNOME shortcut (Settings → Keyboard → Custom Shortcuts) that runs `main.py --trigger`, registers the app in the menu as `Ekran OCR` (`~/.local/share/applications/io.github.denizstyy.EkranOCR.desktop`) and grants it screenshot permission. The tray app has no window, so it cannot show GNOME's permission dialog itself; that is why the permission is granted during setup. The permission is granted to the `io.github.denizstyy.EkranOCR` identity; since unsandboxed (non-Flatpak) programs can claim that identity, in practice it lets local programs in your session take screenshots without asking. To undo: `.venv/bin/python main.py --uninstall-gnome-shortcut`.
  Then start the app as usual (`.venv/bin/python main.py`); the shortcut starts a selection in the running app, or runs once if it is not running. `--live` is not supported on Wayland (a frozen screenshot is used).
- **Linux (Wayland, other desktops):** In your desktop's keyboard settings, bind a shortcut to `<venv python> <project>/main.py --trigger`. Screenshots go through xdg-desktop-portal; your desktop may ask for permission.
- **macOS:** Tray mode is not supported (tkinter main-thread limitation). `--once` mode may work.

## Development

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
