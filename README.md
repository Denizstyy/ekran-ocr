# Ekran Görüntüsü ve OCR Metin Çıkarıcı

**Türkçe** · [English](README.en.md) · [Web sitesi](https://ekran-ocr.vercel.app)

Sistem tepsisinde arka planda çalışır. **Ctrl+Shift+X** ile ekranda bir alan seçersiniz; uygulama alandaki metni (Türkçe + İngilizce) okur, temizler, panoya kopyalar ve küçük bir bildirim gösterir. Son 5 metin tepsi menüsünden tekrar kopyalanabilir.

## Yapı

```
ekran-ocr/
├── main.py           # Giriş noktası: tepsi modu (varsayılan) veya --once
├── i18n.py           # Arayüz metinleri (Türkçe / English)
├── tray_app.py       # pystray simgesi/menüsü, geçmiş, worker iş parçacığı
├── hotkey.py         # Global kısayol (Windows: RegisterHotKey, Linux X11: pynput, Wayland: trigger.py)
├── trigger.py        # Wayland: `--trigger` ile tetiklenen Unix soketi
├── gnome_shortcut.py # Wayland: GNOME özel kısayolunu kurar/kaldırır
├── app_identity.py   # Wayland: sabit uygulama kimliği ve ekran görüntüsü izni
├── wayland_capture.py# Wayland: xdg-desktop-portal ile ekran görüntüsü
├── platform_info.py  # Wayland / GNOME algılama
├── pipeline.py       # Yakala -> OCR -> temizle -> panoya kopyala akışı
├── capture.py        # mss ile yakalama, Region, DPI ayarı
├── overlay.py        # tkinter tam ekran seçim overlay'i
├── preprocess.py     # Gri tonlama, koyu tema ters çevirme, büyütme, kontrast, keskinlik
├── ocr.py            # Tesseract (pytesseract) entegrasyonu
├── text_cleaner.py   # Boşluk / bozuk satır sonu temizliği
├── clipboard.py      # pyperclip + tkinter yedeği
├── status_window.py  # Sağ altta kendiliğinden kapanan durum penceresi
├── site/             # Tanıtım sitesi (Vercel)
├── tests/            # pytest testleri
├── requirements-dev.txt
└── requirements.txt
```

## Kurulum

### 1. Tesseract programı

- **Windows:** UB Mannheim Tesseract kurulum dosyasını indirin (github.com/UB-Mannheim/tesseract/wiki).
  Kurulumda **Additional language data → Turkish** seçeneğini işaretleyin. Varsayılan konum
  (`C:\Program Files\Tesseract-OCR`) otomatik bulunur. Farklı bir yere kurduysanız
  `TESSERACT_CMD` ortam değişkenine `tesseract.exe` yolunu yazın.
- **Linux (Debian/Ubuntu):**
  ```bash
  sudo apt install tesseract-ocr tesseract-ocr-tur tesseract-ocr-eng \
                   python3-tk python3-pil.imagetk python3-evdev xclip wl-clipboard python3-gi gir1.2-ayatanaappindicator3-0.1
  ```

### 2. Python paketleri

```bash
python -m venv .venv                          # Linux: python3 -m venv --system-site-packages .venv
.venv\Scripts\activate                        # Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Linux'ta `--system-site-packages` seçeneği, apt ile kurulan `python3-gi` paketini venv'in görebilmesi için gerekli; pystray menüsü bu pakete ihtiyaç duyar.

## Kullanım

```bash
python main.py                       # tepsi modu (Windows'ta konsolsuz: pythonw main.py)
python main.py --hotkey ctrl+alt+t   # farklı kısayol
python main.py --ui-lang en          # İngilizce arayüz (varsayılan: sistem dili)
python main.py --once                # tek seferlik: seç -> kopyala -> çık
python main.py --once --debug-dir debug   # ham ve ön işlenmiş görüntüleri kaydet
```

**Tepsi menüsü:** Alan Seç ve Metni Kopyala · Son kopyalananlar (son 5) · OCR dili: TR+EN / EN · Arayüz dili: Türkçe / English · Çıkış
Windows'ta simgeye sol tıklamak da seçimi başlatır.

**Seçim ekranı:** sol tık + sürükle ile seçin · `Esc` / sağ tık ile iptal edin.

**İpuçları:**
- Tek satır ya da küçük alanlarda `--psm 7` veya `--psm 6` daha iyi sonuç verebilir.
- Kod, tablo ya da liste kopyalarken `--keep-lines` satırların birleştirilmesini engeller.

**Arayüz dili:** Menüler, bildirimler ve hata mesajları Türkçe ya da İngilizce olabilir. Sistem dili Türkçeyse Türkçe, değilse İngilizce açılır; tepsi menüsünden ya da `--ui-lang` ile değiştirilebilir. OCR dili bundan bağımsızdır.

## Platform notları

- **Windows:** DPI ölçeklemesi ve çoklu monitör desteklenir. Kısayol başka bir program tarafından kullanılıyorsa bildirim çıkar; bu durumda `--hotkey` ile başka bir kısayol seçin.
- **Linux (X11):** Ek ayar gerekmez. GNOME'da tepsi simgesinin görünmesi için "AppIndicator" eklentisi gerekir (Ubuntu'da hazır gelir).
- **Linux (Wayland, GNOME):** Wayland uygulamaların tüm klavyeyi dinlemesine ve ekranı doğrudan okumasına izin vermez. Bu yüzden bir kez şu komutu çalıştırın:
  ```bash
  .venv/bin/python main.py --install-gnome-shortcut      # farklı kısayol: --hotkey ctrl+alt+t
  ```
  Bu komut GNOME'a (Ayarlar → Klavye → Özel Kısayollar) `main.py --trigger` çalıştıran bir kısayol ekler, uygulamayı menüye `Ekran OCR` olarak kaydeder (`~/.local/share/applications/io.github.denizstyy.EkranOCR.desktop`) ve ona ekran görüntüsü izni verir. Tepsi uygulaması penceresiz çalıştığı için GNOME'un izin penceresini kendisi açamaz; izin bu yüzden kurulumda verilir. İzin `io.github.denizstyy.EkranOCR` kimliğine verilir; Flatpak dışında çalışan programlar bu kimliği kullanabildiğinden, bu izin pratikte o kullanıcı oturumundaki yerel programların sormadan ekran görüntüsü alabilmesi demektir. Geri almak için: `.venv/bin/python main.py --uninstall-gnome-shortcut`.
  Ardından uygulamayı her zamanki gibi başlatın (`.venv/bin/python main.py`); kısayol, açık olan uygulamada seçimi başlatır, uygulama kapalıysa tek seferlik çalışır. Wayland'de `--live` desteklenmez (dondurulmuş görüntü kullanılır).
- **Linux (Wayland, diğer masaüstleri):** Masaüstünüzün klavye ayarlarında `<venv python> <proje>/main.py --trigger` komutuna bir kısayol atayın. Ekran görüntüsü xdg-desktop-portal üzerinden alınır; masaüstünüz izin sorabilir.
- **macOS:** Tepsi modu desteklenmez (tkinter ana iş parçacığı kısıtı). `--once` modu çalışabilir.

## Geliştirme

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
