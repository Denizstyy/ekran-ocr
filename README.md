# Ekran Görüntüsü ve OCR Metin Çıkarıcı

**Türkçe** · [English](README.en.md) · [Web sitesi](https://ekran-ocr.vercel.app)

Sistem tepsisinde arka planda çalışır. **Ctrl+Shift+X** ile ekranda bir alan seçersiniz; uygulama alandaki metni (Türkçe + İngilizce) okur, temizler, panoya kopyalar ve küçük bir bildirim gösterir. Son 5 metin tepsi menüsünden tekrar kopyalanabilir.

## Yapı

```
ekran-ocr/
├── main.py           # Giriş noktası: tepsi modu (varsayılan) veya --once
├── i18n.py           # Arayüz metinleri (Türkçe / English)
├── tray_app.py       # pystray simgesi/menüsü, geçmiş, worker iş parçacığı
├── hotkey.py         # Global kısayol (Windows: RegisterHotKey, Linux: pynput)
├── pipeline.py       # Yakala -> OCR -> temizle -> panoya kopyala akışı
├── capture.py        # mss ile yakalama, Region, DPI ayarı
├── overlay.py        # tkinter tam ekran seçim overlay'i
├── preprocess.py     # Gri tonlama, koyu tema ters çevirme, büyütme, kontrast, keskinlik
├── ocr.py            # Tesseract (pytesseract) entegrasyonu
├── text_cleaner.py   # Boşluk / bozuk satır sonu temizliği
├── clipboard.py      # pyperclip + tkinter yedeği
├── status_window.py  # Sağ altta kendiliğinden kapanan durum penceresi
├── site/             # Tanıtım sitesi (Vercel)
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
                   python3-tk xclip python3-gi gir1.2-ayatanaappindicator3-0.1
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
- **Linux:** X11 oturumu gerekir. Wayland'de ekran yakalama da global kısayol da çalışmaz; giriş ekranında "Xorg" oturumunu seçin. GNOME'da tepsi simgesinin görünmesi için "AppIndicator" eklentisi gerekir.
- **macOS:** Tepsi modu desteklenmez (tkinter ana iş parçacığı kısıtı). `--once` modu çalışabilir.
