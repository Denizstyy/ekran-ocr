# Wayland (GNOME) Desteği — Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uygulamanın GNOME Wayland oturumunda (tepsi + `--once`) Xorg'a geçmeden çalışması.

**Architecture:** Wayland algılanınca ekran görüntüsü mss yerine xdg-desktop-portal Screenshot ile alınır; global kısayol pynput yerine bir Unix soket tetiğiyle gelir; GNOME özel kısayolu `main.py --trigger` çalıştırıp bu soketi dürter. X11/Windows yolları değişmez.

**Tech Stack:** Python 3.14, tkinter (XWayland), PyGObject `Gio` (apt `python3-gi`), gsettings CLI, pytest.

**Spec:** `docs/superpowers/specs/2026-12-09-wayland-destegi-design.md`

## Global Constraints

- Yeni pip çalışma zamanı bağımlılığı yok; yalnızca geliştirme için `pytest` (`requirements-dev.txt`).
- Windows ve Linux/X11 davranışı değişmez: Wayland dışı her yol bugünkü kodu çalıştırır.
- Kullanıcıya görünen her yeni metin `i18n.STRINGS`'e hem `tr` hem `en` olarak eklenir; kod içinde düz metin yok.
- GNOME ayarları yalnızca `--install-gnome-shortcut` / `--uninstall-gnome-shortcut` ile değişir; tepsi uygulaması sadece hatırlatır.
- Soket yolu: `$XDG_RUNTIME_DIR/ekran-ocr.sock` (değişken yoksa `/tmp/ekran-ocr-<uid>.sock`).
- gsettings anahtar yolu: `/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ekran-ocr/`, kısayol adı `Ekran OCR`.
- Wayland'de `--live` desteklenmez: dondurulmuş moda düşülür, stderr'e uyarı yazılır.
- Testler repo kökünden `.venv/bin/python -m pytest` ile çalışır.

## Review Focus

1. Uygulama çökünce kalan bayat soket dosyası → sonraki açılış sorunsuz dinlemeye başlamalı (Task 2 testi).
2. Uygulama zaten açıkken ikinci kopya başlatılırsa → ilkinin soketini çalmamalı, anlaşılır hata vermeli (Task 2 testi).
3. Kullanıcının mevcut başka GNOME özel kısayolları → kurulum/kaldırma onlara dokunmamalı (Task 3 testi).
4. Kurulum iki kez çalıştırılırsa → listede tek giriş kalmalı, bağlama güncellenmeli (Task 3 testi).
5. Python/main.py yolunda boşluk veya Türkçe karakter → komut doğru tırnaklanmalı (Task 3 testi).

---

### Task 1: Geliştirme ortamı + Wayland algılama

**Files:**
- Create: `requirements-dev.txt` (`-r requirements.txt` ve `pytest>=8`)
- Create: `platform_info.py`
- Create: `tests/test_platform_info.py`
- Modify: `.gitignore` (`.pytest_cache/` yoksa ekle)

**Interfaces:**
- Produces: `platform_info.is_wayland(env: Mapping[str, str] | None = None, platform: str | None = None) -> bool`; `platform_info.is_gnome(env: Mapping[str, str] | None = None) -> bool`. `None` → `os.environ` / `sys.platform`.

- [ ] **Step 1: venv kur**

Run: `python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements-dev.txt`
Expected: hatasız biter; `.venv/bin/python -c "import gi, pytest"` çıktısız döner.

- [ ] **Step 2: Failing testleri yaz**

```python
from platform_info import is_wayland, is_gnome

def test_wayland_display_means_wayland():
    assert is_wayland({"WAYLAND_DISPLAY": "wayland-0"}, platform="linux")

def test_session_type_wayland():
    assert is_wayland({"XDG_SESSION_TYPE": "wayland"}, platform="linux")

def test_x11_session_is_not_wayland():
    assert not is_wayland({"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}, platform="linux")

def test_windows_never_wayland():
    assert not is_wayland({"WAYLAND_DISPLAY": "wayland-0"}, platform="win32")

def test_gnome_detection_handles_ubuntu_prefix():
    assert is_gnome({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"})
    assert not is_gnome({"XDG_CURRENT_DESKTOP": "KDE"})
    assert not is_gnome({})
```

- [ ] **Step 3: Çalıştır, FAIL gör** — `.venv/bin/python -m pytest tests/test_platform_info.py -v` → `ModuleNotFoundError: platform_info`
- [ ] **Step 4: `platform_info.py`'yi yaz.** `is_wayland`: `platform.startswith("linux")` ve (`WAYLAND_DISPLAY` dolu veya `XDG_SESSION_TYPE == "wayland"`). `is_gnome`: `XDG_CURRENT_DESKTOP` `:` ile bölünüp herhangi biri büyük/küçük harf duyarsız `gnome`.
- [ ] **Step 5: Çalıştır, PASS gör**
- [ ] **Step 6: Commit** — `git add requirements-dev.txt platform_info.py tests/ .gitignore && git commit -m "Wayland/GNOME oturum algılama ve test altyapısı"`

---

### Task 2: Soket tetiği (Wayland'de kısayolun yerine)

**Files:**
- Create: `trigger.py`
- Modify: `hotkey.py` (`create_hotkey`)
- Modify: `i18n.py` (yeni anahtarlar)
- Test: `tests/test_trigger.py`

**Interfaces:**
- Consumes: `platform_info.is_wayland()`; `hotkey.HotkeyError`, `hotkey.Combo`.
- Produces:
  - `trigger.socket_path() -> pathlib.Path`
  - `class trigger.SocketTrigger(combo: Combo, callback: Callable[[], None], path: Path | None = None)` — `start() -> None` (HotkeyError fırlatabilir), `stop() -> None`, `combo` özelliği. Daemon iş parçacığında `accept` döngüsü; gelen satır `capture` ise `callback()` (istisnaları yut + `hotkey.handler_error` ile stderr'e yaz). Soket izni `0o600`. `stop()` soketi kapatır ve dosyayı siler.
  - `trigger.send_trigger(path: Path | None = None, timeout: float = 1.0) -> bool` — bağlanıp `b"capture\n"` gönderir; bağlanamazsa `False`.
  - `hotkey.create_hotkey(...)`: Linux'ta `is_wayland()` ise `SocketTrigger` döndürür (lazy import, döngüsel import yok).
- i18n: `trigger.already_running` ("Ekran OCR zaten çalışıyor." / "Ekran OCR is already running."), `trigger.bind_failed` (`{error}` ile).

- [ ] **Step 1: Failing testleri yaz** (`tmp_path` ile özel soket yolu; olay bekleme `threading.Event().wait(2)`)

```python
def test_send_trigger_calls_callback(tmp_path): ...
    # SocketTrigger(parse_combo("ctrl+shift+x"), ev.set, path=p).start(); send_trigger(p) is True; ev.wait(2) is True

def test_send_trigger_without_listener_returns_false(tmp_path):
    assert send_trigger(tmp_path / "yok.sock") is False

def test_stale_socket_file_is_replaced(tmp_path): ...
    # önce p yolunda bind edilip kapatılmış (dinlenmeyen) bir AF_UNIX soket dosyası bırak; start() hata vermez; send_trigger(p) çalışır

def test_second_instance_refused(tmp_path): ...
    # ilk SocketTrigger dinlerken ikincisinin start()'ı HotkeyError; ilk hâlâ tetiklenebilir

def test_stop_removes_socket_file(tmp_path): ...
    # stop() sonrası p.exists() is False

def test_unknown_message_ignored(tmp_path): ...
    # ham sokete b"hello\n" yaz; callback çağrılmaz (ev.wait(0.3) is False)

def test_create_hotkey_returns_socket_trigger_on_wayland(monkeypatch):
    # monkeypatch hotkey modülünün kullandığı is_wayland → True, sys.platform "linux"; isinstance(..., SocketTrigger)
```

- [ ] **Step 2: Çalıştır, FAIL gör** — `.venv/bin/python -m pytest tests/test_trigger.py -v`
- [ ] **Step 3: `trigger.py`'yi yaz + `create_hotkey`'i güncelle.** Bayat dosya: yol varsa önce `send`siz `connect` dene; bağlanırsa `HotkeyError(t("trigger.already_running"))`, `ConnectionRefusedError`/`FileNotFoundError` ise `unlink` edip bind et.
- [ ] **Step 4: Çalıştır, PASS gör** (tüm suite)
- [ ] **Step 5: Commit** — `"Wayland için Unix soket tetiği"`

---

### Task 3: GNOME özel kısayolunu kurma/kaldırma

**Files:**
- Create: `gnome_shortcut.py`
- Test: `tests/test_gnome_shortcut.py`

**Interfaces:**
- Consumes: `hotkey.Combo`.
- Produces:
  - `KEY_PATH = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/ekran-ocr/"`
  - `combo_to_gnome_binding(combo: Combo) -> str` — sıra `<Control><Alt><Shift><Super>` + tuş; harf/rakam küçük harf, F tuşu `F5` biçiminde.
  - `parse_path_list(text: str) -> list[str]` — gsettings çıktısı: `@as []`, `[]`, `['/a/', '/b/']`.
  - `format_path_list(paths: list[str]) -> str` — `['/a/', '/b/']` (`ast.literal_eval` ile geri okunabilir).
  - `trigger_command(python: str | None = None, script: str | None = None) -> str` — `shlex.join([python or sys.executable, script or <main.py mutlak yolu>, "--trigger"])`.
  - `Runner = Callable[[list[str]], str]` (stdout döndürür, hata olursa `subprocess.CalledProcessError`); varsayılan `gsettings` çağıran `_run`.
  - `install(combo: Combo, run: Runner = _run) -> None`, `uninstall(run: Runner = _run) -> None`, `is_installed(run: Runner = _run) -> bool` (listede `KEY_PATH` var mı).
  - Şema adları: liste `org.gnome.settings-daemon.plugins.media-keys custom-keybindings`; tekil `org.gnome.settings-daemon.plugins.media-keys.custom-keybinding:{KEY_PATH}` anahtarları `name`, `command`, `binding`.

- [ ] **Step 1: Failing testleri yaz** (sahte runner: `dict` tabanlı küçük gsettings taklidi, `get`/`set` komutlarını kaydeder)

```python
def test_binding_ctrl_shift_x():
    assert combo_to_gnome_binding(parse_combo("ctrl+shift+x")) == "<Control><Shift>x"

def test_binding_super_alt_f5():
    assert combo_to_gnome_binding(parse_combo("win+alt+f5")) == "<Alt><Super>F5"

def test_parse_empty_lists():
    assert parse_path_list("@as []") == [] and parse_path_list("[]\n") == []

def test_roundtrip_path_list():
    paths = ["/x/custom0/", KEY_PATH]
    assert parse_path_list(format_path_list(paths)) == paths

def test_install_keeps_existing_shortcuts(): ...
    # başlangıç listesi ['/x/custom0/'] → install sonrası ['/x/custom0/', KEY_PATH]; name/command/binding set edildi

def test_install_twice_no_duplicate(): ...
    # iki kez install (ikincisinde farklı combo) → KEY_PATH listede 1 kez, binding son combo

def test_uninstall_removes_only_ours(): ...
    # ['/x/custom0/', KEY_PATH] → ['/x/custom0/']; is_installed False

def test_command_quotes_paths_with_spaces():
    cmd = trigger_command("/home/a b/.venv/bin/python", "/home/a b/ekran ocr/main.py")
    assert shlex.split(cmd) == ["/home/a b/.venv/bin/python", "/home/a b/ekran ocr/main.py", "--trigger"]
```

- [ ] **Step 2: Çalıştır, FAIL gör** — `.venv/bin/python -m pytest tests/test_gnome_shortcut.py -v`
- [ ] **Step 3: `gnome_shortcut.py`'yi yaz.** `uninstall` ayrıca `gsettings reset-recursively` ile tekil anahtarları temizler.
- [ ] **Step 4: Çalıştır, PASS gör**
- [ ] **Step 5: Commit** — `"GNOME özel kısayolunu kuran/kaldıran modül"`

---

### Task 4: Komut satırı bayrakları + tepsi hatırlatması

**Files:**
- Modify: `main.py` (`parse_args`, `main`)
- Modify: `tray_app.py` (`TrayApp.run`)
- Modify: `i18n.py`
- Test: `tests/test_main_cli.py`

**Interfaces:**
- Consumes: `trigger.send_trigger`, `gnome_shortcut.install/uninstall/is_installed/combo_to_gnome_binding`, `platform_info.is_wayland/is_gnome`, `hotkey.parse_combo`.
- Produces: bayraklar `--trigger`, `--install-gnome-shortcut`, `--uninstall-gnome-shortcut` (ikisi `--hotkey`'i kullanır).
  - `--trigger`: `send_trigger()` True → 0; değilse `run_once` ile aynı akış.
  - `--install-gnome-shortcut`: `install(parse_combo(args.hotkey))`, başarıda `gnome.installed` (`{combo}` ile) yazdır → 0; `FileNotFoundError`/`CalledProcessError` → `gnome.failed` → 6.
  - `--uninstall-gnome-shortcut`: `uninstall()` → `gnome.removed` → 0; hata → 6.
  - `TrayApp.run`: `is_wayland() and is_gnome() and not is_installed()` ise `worker.request_notice(t("gnome.reminder.title"), t("gnome.reminder.msg"))` — `is_installed` hatası sessizce yutulur.
- i18n: `cli.trigger`, `cli.install_gnome`, `cli.uninstall_gnome`, `gnome.installed`, `gnome.removed`, `gnome.failed` (`{error}`), `gnome.reminder.title` ("Kısayol kurulu değil" / "Shortcut not installed"), `gnome.reminder.msg` (`python main.py --install-gnome-shortcut` komutunu söyler).

- [ ] **Step 1: Failing testleri yaz** (`main.main([...])` çağrılır; `monkeypatch` ile `main` modülündeki `send_trigger`, `run_once`, `gnome_shortcut.install` değiştirilir)

```python
def test_trigger_sends_and_exits_zero(monkeypatch): ...      # send_trigger→True; run_once çağrılmaz; dönüş 0
def test_trigger_falls_back_to_once(monkeypatch): ...         # send_trigger→False; run_once çağrılır
def test_install_passes_hotkey(monkeypatch): ...              # ["--install-gnome-shortcut","--hotkey","ctrl+alt+t"] → install(Combo{ctrl,alt}, "t"); 0
def test_install_failure_returns_6(monkeypatch): ...          # install FileNotFoundError fırlatır → 6
```

- [ ] **Step 2: Çalıştır, FAIL gör**
- [ ] **Step 3: Uygula** (`main.py` modül seviyesinde `from trigger import send_trigger` ve `import gnome_shortcut`, testlerin patch'leyebilmesi için)
- [ ] **Step 4: Çalıştır, PASS gör** (tüm suite)
- [ ] **Step 5: Commit** — `"--trigger ve GNOME kısayolu bayrakları, Wayland hatırlatması"`

---

### Task 5: Portal ile ekran görüntüsü

**Files:**
- Create: `wayland_capture.py`
- Modify: `capture.py` (`CaptureError`, `grab_virtual_screen`)
- Modify: `pipeline.py` (`select_and_capture`)
- Modify: `tray_app.py` (`CaptureWorker._do_capture`), `main.py` (`run_once`)
- Modify: `i18n.py`

**Interfaces:**
- Consumes: `platform_info.is_wayland()`.
- Produces:
  - `capture.CaptureError(RuntimeError)`.
  - `wayland_capture.grab_screen_portal(timeout_s: float = 15.0) -> PIL.Image.Image` (RGB) — hata: `CaptureError`.
  - `wayland_capture.logical_screen() -> capture.Region` — geçici `tk.Tk()` (withdraw) ile `Region(0, 0, winfo_screenwidth, winfo_screenheight)`, sonra destroy.
  - `capture.grab_virtual_screen()`: Wayland'de `(grab_screen_portal(), logical_screen())`; diğerlerinde değişmez. `crop_from_snapshot` oran farkını zaten ölçekler.
  - `pipeline.select_and_capture(live)`: Wayland'de `live=True` ise stderr'e `capture.wayland_no_live` yazar ve dondurulmuş yola geçer.
  - `CaptureWorker._do_capture`: `CaptureError` → `show_status_safe(title=t("capture.failed.title"), message=str(exc), kind="error", timeout_ms=8000, ...)`. `run_once`: `CaptureError` → stderr + dönüş 5.
- Portal ayrıntısı (kendi `GLib.MainContext`'i, pystray'in GTK döngüsüne karışmamak için):
  1. `conn = Gio.bus_get_sync(Gio.BusType.SESSION)`; `token = "ekranocr" + uuid4().hex`; `sender = conn.get_unique_name()[1:].replace(".", "_")`; `req = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"`.
  2. `ctx = GLib.MainContext(); ctx.push_thread_default()`; `conn.signal_subscribe("org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response", req, None, Gio.DBusSignalFlags.NONE, cb)` — abonelik çağrıdan **önce**.
  3. `conn.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Screenshot", "Screenshot", GLib.Variant("(sa{sv})", ("", {"handle_token": GLib.Variant("s", token), "interactive": GLib.Variant("b", False)})), None, Gio.DBusCallFlags.NONE, -1, None)`.
  4. `ctx.iteration(True)` döngüsü yanıt gelene ya da `timeout_s` dolana kadar (zaman aşımı için `GLib.timeout_source_new` bu bağlama eklenir); sonunda `signal_unsubscribe`, `pop_thread_default`.
  5. Yanıt `0` → `results["uri"]` (`file://`, `urllib.parse.unquote`) → `Image.open(...).convert("RGB")` belleğe yüklenir, dosya `unlink`. `1` → `capture.portal_denied`; diğer → `capture.portal_failed`; zaman aşımı → `capture.portal_timeout`; `gi` yoksa → `capture.no_gi` (apt `python3-gi` + `--system-site-packages` söyler).
- i18n: `capture.failed.title`, `capture.portal_denied`, `capture.portal_failed`, `capture.portal_timeout`, `capture.no_gi`, `capture.wayland_no_live`.

- [ ] **Step 1: Uygula** (portal gerçek oturum ister; birim testi yok, Review Focus'ta değil — elle doğrulanır)
- [ ] **Step 2: Mevcut suite'i çalıştır** — `.venv/bin/python -m pytest -q` → hepsi PASS
- [ ] **Step 3: Elle doğrula: yalnızca yakalama** — `.venv/bin/python main.py --once --capture-only --save /tmp/eocr.png` → seçim ekranı karartılmış gerçek masaüstünü gösterir (siyah değil); seçilen alan `/tmp/eocr.png`'de doğru bölge. İlk çalıştırmada GNOME izin sorarsa kullanıcı onaylar.
- [ ] **Step 4: Elle doğrula: OCR + pano** — `.venv/bin/python main.py --once` → metin stdout'ta ve `wl-paste` çıktısında.
- [ ] **Step 5: Commit** — `"Wayland'de ekran görüntüsünü xdg-desktop-portal ile al"`

---

### Task 6: Belgeler + uçtan uca doğrulama

**Files:**
- Modify: `README.md`, `README.en.md` (Linux kurulumu: `wl-clipboard` ekle; "Wayland'de çalışmaz" notu yerine Wayland/GNOME adımları: `--install-gnome-shortcut`, ilk ekran görüntüsü izni, `--live` desteklenmez, GNOME dışı masaüstlerinde kısayolu `main.py --trigger` komutuna elle bağlama; geliştirme: `requirements-dev.txt` + `python -m pytest`). `hotkey.py` modül docstring'ine Wayland satırı.

- [ ] **Step 1: README'leri güncelle** (iki dil aynı içerik)
- [ ] **Step 2: Uçtan uca** — `.venv/bin/python main.py --install-gnome-shortcut` → `gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings` çıktısında `ekran-ocr` yolu; `.venv/bin/python main.py` (tepsi) açıkken Ctrl+Shift+X → seçim → bildirim → pano dolu; tepsi menüsü görünür.
- [ ] **Step 3: Tüm testler** — `.venv/bin/python -m pytest -q` → PASS
- [ ] **Step 4: Commit** — `"README: Wayland/GNOME kurulumu"`
