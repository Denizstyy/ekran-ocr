# Wayland (GNOME) desteği — kısa tasarım

## Amaç ve neden
Uygulama bugün Linux'ta yalnızca X11 oturumunda çalışıyor. Ubuntu/GNOME 50'nin
varsayılan Wayland oturumunda Xorg'a geçmeden kullanılabilmesi isteniyor:
Ctrl+Shift+X → alan seç → metin panoda, tepsi simgesi ve geçmiş aynen çalışır.

## Hedefler / hedef dışı
- Hedef: GNOME Wayland'de tepsi modu ve `--once` modu tam çalışır.
- Hedef: Windows ve Linux/X11 davranışı değişmez.
- Hedef dışı: KDE/wlroots için otomatik kısayol kurulumu (tetik komutu orada da
  çalışır, kısayolu kullanıcı masaüstü ayarlarından elle tanımlar).
- Hedef dışı: Wayland'de `--live` (canlı, yarı saydam) mod. Wayland'de dondurulmuş
  moda düşülür ve uyarı yazılır.

## Yaklaşımlar (kısayol)
1. **GNOME özel klavye kısayolu + tetik komutu — seçilen.** Güvenilir, GNOME'un
   kendi mekanizması. Dezavantajı: GNOME'a özel kurulum.
2. GlobalShortcuts portalı. Masaüstünden bağımsız ama Flatpak dışı uygulamalarda
   kimlik kaydı gerektiriyor, GNOME'da henüz oturmamış. Elendi.
3. pynput (mevcut). Wayland güvenlik modeli global klavye dinlemeye izin vermiyor.

## Tasarım
- **Algılama:** `platform_info.is_wayland()` → Linux'ta `WAYLAND_DISPLAY` veya
  `XDG_SESSION_TYPE=wayland`.
- **Ekran yakalama:** Wayland'de mss yerine `org.freedesktop.portal.Screenshot`
  (interactive=false) çağrılır; `python3-gi`'nin Gio DBus API'si kullanılır (yeni pip
  bağımlılığı yok). Portal'ın verdiği PNG okunup geçici dosya silinir. Ekran sınırları
  Tk'dan (XWayland mantıksal boyutu) alınır; `crop_from_snapshot` piksel/mantıksal
  oran farkını zaten ölçekliyor, bu sayede ölçeklenmiş ekranlarda da doğru kırpılır.
  Seçim penceresi (tkinter, XWayland üzerinde) değişmez.
- **Kısayol (tetik):** Wayland'de `create_hotkey` pynput yerine `SocketTrigger`
  döndürür (aynı `start/stop` arayüzü). Tepsi uygulaması
  `$XDG_RUNTIME_DIR/ekran-ocr.sock` Unix soketini dinler. `main.py --trigger` bu
  sokete "capture" yazar; uygulama açık değilse `--once` gibi tek seferlik çalışır.
- **GNOME kısayolu kurulumu:** `main.py --install-gnome-shortcut` (isteğe bağlı
  `--hotkey` ile) gsettings'e özel kısayol ekler/günceller: ad "Ekran OCR", bağlama
  `<Control><Shift>x`, komut `<python yolu> <main.py yolu> --trigger`. Ayarları
  kullanıcı bu komutu çalıştırınca değiştirir; uygulama kendiliğinden değiştirmez.
  Tepsi modu Wayland'de açılırken kısayol kurulu değilse bunu hatırlatan bir bildirim
  gösterir. `--uninstall-gnome-shortcut` geri alır.
- **Pano:** pyperclip Wayland'de `wl-copy` kullanır; README'ye `wl-clipboard` eklenir.
- **Metinler:** Yeni mesajlar `i18n.py`'ye Türkçe + İngilizce eklenir.
- **Belgeler:** README.md ve README.en.md'deki "Wayland çalışmaz" notu, Wayland
  kurulum adımlarıyla değiştirilir.
- **Testler:** Repoda test yok; saf parçalar için pytest eklenir: kombinasyon →
  GNOME bağlama dönüşümü, Wayland algılama, soket tetik gidiş-dönüşü, gsettings liste
  ayrıştırma/güncelleme. Portal ve ekran kısmı elle (bu makinede) doğrulanır.

## Builder'a kalanlar
Modül/fonksiyon adları, hata mesajlarının tam metni, portal yanıt bekleme süresi
(makul bir zaman aşımı).
