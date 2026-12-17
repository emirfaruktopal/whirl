# Whirl

Dolphin'de dosyaları seçin ya da sürükleyin, tek başına bir tuşa dokunun; imlecin yanında bir çark açılır:

| Tuş | Çark | Ne yapar |
|---|---|---|
| **Shift** | Dönüştür | Başka bir formata çevirir |
| **Ctrl** | Araçlar | Sıkıştır, küçült, döndür, PDF birleştir/böl, sesi kaldır… |
| **Alt** | Eylemler | Telefona gönder, rafa koy, kopyala, taşı, yolu kopyala, terminal, zip |

Çark açıkken başka bir tuşa dokunmak çarkı değiştirir (sürüklerken de); aynı tuş çarkı kapatır.
Çarkın üstündeki çubuğa tıklayarak da geçilebilir. Ctrl+tıklama ve Alt+sürükleme gibi
kullanımlar etkilenmez: tuşa basılıyken fareye basılırsa çark açılmaz.

Sonuç orijinalin yanına kaydedilir. Her şey yerelde çalışır, hiçbir dosya ağa gönderilmez
(yalnızca "Telefona gönder", KDE Connect ile kendi cihazınıza yollar).

Durum: **0.2.0**. KDE Plasma 6 + Dolphin.

## Formatlar

| Tür | Biçimler | Not |
|---|---|---|
| Görsel | JPG, PNG, WebP, HEIC, TIFF, AVIF, BMP, GIF, ICO | PDF'ye de; SVG yalnızca giriş |
| Ses | MP3, M4A, WAV, FLAC, OGG, Opus, AIFF, WMA, AAC | |
| Video | MP4, MOV, MKV, WebM, AVI, WMV, GIF | Videodan MP3 |
| PDF | → DOCX, PPTX, JPG, PNG, EPUB, TXT, MD | Görseller tüm sayfalar, 300 DPI, bir klasöre |
| Belge | DOCX, Markdown, TXT, EPUB, HTML | Pages, RTF, DOC yalnızca giriş |
| Slayt | PPTX → PDF, JPG, PNG | PPT yalnızca giriş; PDF → PPTX |
| Tablo | XLSX, ODS, CSV, TSV | PDF'ye de; XLS yalnızca giriş |
| Altyazı | SRT, VTT | TXT'ye de |
| Arşiv | ZIP, TAR, TAR.GZ | RAR yalnızca giriş |

Belge, slayt ve tablo için LibreOffice, Markdown ve EPUB için Pandoc gerekir; yoksa ilgili
dilimler gri görünür. PDF → DOCX/PPTX, LibreOffice'in PDF içe aktarmasıyla yapılır: düzen
korunur ama metin çoğu zaman düzenlenebilir paragraflar yerine kutular hâlinde gelir.
PDF → MD/EPUB yalnızca metni alır. Linux'ta Pages çıktısı ve PDF → XLSX için araç yoktur.

## Kullanım

1. Dolphin'de bir ya da daha çok dosya seçin.
2. Shift'e dokunup bırakın (tek başına; Shift+harf tetiklemez).
3. Çarktan formatı seçin:
   - fare ile tıklayın, ya da
   - ok tuşları / Tab ile gezip Enter, ya da
   - 1–9 rakamlarıyla doğrudan seçin.
4. Kapatmak için Esc, ortadaki daireye ya da çarkın dışına tıklama, ya da yeniden Shift.

Sürükleyerek de olur: dosyayı Dolphin'den sürüklerken Shift'e dokunup bırakın, çark açılır;
dosyayı istediğiniz dilimin üzerine bırakın. Ortaya ya da çarkın dışına bırakmak hiçbir şey yapmaz.
Bırakma her zaman "kopyala" sayılır, orijinal yerinde kalır. Sürüklerken "Diğer…" üzerinde
kısa süre durmak sonraki sayfayı açar.

Araçlar seçimin türüne göre değişir: görselde Sıkıştır, Yarıya küçült, Döndür 90°, Tek PDF yap;
PDF'de Sıkıştır, Sayfalara böl, (birden çok PDF'de) Birleştir; videoda Sıkıştır, Sesi kaldır,
Kare al, Döndür 90°; seste Sıkıştır (MP3), Ses düzeyini eşitle, Etiketleri sil. Çıktı
`foto (küçük).jpg` gibi ayrı bir dosyadır. Raf, her zaman üstte duran küçük bir penceredir;
dosyaları oradan başka bir yere sürükleyebilirsiniz (her zaman kopyalanır). Kopyala ve Taşı
bir klasör sorar ve var olan dosyanın üzerine yazmaz. Eylemler şimdilik yalnızca dosyalarla
çalışır, klasörlerle değil.

Gri dilimler eksik bir aracı gösterir ("ffmpeg gerekli" gibi); tıklayınca kurulum komutu bildirilir.
Sekizden çok format varsa "Diğer…" dilimi sonraki sayfaya geçer.

Seçimden sonra çark açık kalır: seçilen dilim içten dışa ilerlemeyle dolar, ortada yüzde
görünür; bitince ✓ gösterip kapanır (hatada dilim kırmızı olur). Uzun bir işte Esc ya da bir
tıklama çarkı gizler; dönüşüm arka planda sürer ve ilerleme/iptal penceresi açılır.

Bildirimde **Aç**, **Klasörde göster** ve **Geri al** (çıktıyı çöpe taşır) bulunur.

## Nasıl çalışır

Wayland'da uygulamalar küresel klavyeyi ve başka uygulamaların seçimini göremez. Whirl bu yüzden:

- **KWin betiği** (`whirl/kwin/whirl.js`) ile KDE'nin kısayol servisine tek başına "Shift",
  "Ctrl" ve "Alt" kısayolları kaydeder. KWin, tuşa dokunulduğunda etkin pencereyi ve imleç
  konumunu D-Bus ile Whirl'e bildirir. Etkin pencere Dolphin değilse hiçbir şey olmaz.
  Tuşlar Sistem Ayarları → Kısayollar → KWin altında "Whirl" adıyla değiştirilebilir.
- Dolphin'in D-Bus'ta sunduğu **"Kopyala"** eylemini çalıştırıp seçili dosyaları panodan okur
  (`wl-clipboard`). Panonun önceki içeriği hemen geri konur. Not: Plasma'nın pano geçmişinde
  (Klipper) bu kopya bir kayıt olarak görünebilir.
- Çarkı, imlecin bulunduğu ekranda tam ekran ve şeffaf bir pencerede, imlecin konumunda çizer.

Masaüstündeki (Plasma masaüstü) dosyalar şimdilik desteklenmez, yalnızca Dolphin.

## Güvenlik

- Orijinal dosya yalnızca okunur, asla değiştirilmez.
- Aynı adda dosya varsa `ad (1).webp` kullanılır; üzerine yazmak çekirdek düzeyinde imkânsızdır (`os.link`).
- Çıktı, imzası istenen formatla eşleşmeden yayınlanmaz. Hata ve iptalde yarım dosya kalmaz.
- Bir dosyanın hatası diğerlerini durdurmaz. "Geri al" yalnızca sonradan değişmemiş çıktıyı çöpe taşır.

## Kurulum (CachyOS / Arch, KDE Plasma 6)

```bash
sudo pacman -S --needed pyside6 wl-clipboard imagemagick ffmpeg librsvg ghostscript poppler libnotify
```

Belge, slayt, tablo ve Markdown/EPUB için (isteğe bağlı):

```bash
sudo pacman -S --needed libreoffice-fresh pandoc-cli
```

```bash
./install.sh
```

```bash
whirl
```

Oturum açılışında otomatik başlar ve sistem tepsisinde durur (tema: Sistem/Açık/Koyu).
Kaldırmak için `./install.sh --uninstall`.

## Geliştirme

```bash
python -m venv --system-site-packages .venv && .venv/bin/pip install pytest
```

```bash
.venv/bin/python -m pytest
```

Gerçek Dolphin pencereleri açan masaüstü testleri ayrıca çalışır:

```bash
WHIRL_DESKTOP_TESTS=1 .venv/bin/python -m pytest tests/test_desktop.py
```

Çarkların sunduğu her dönüştürmeyi ve aracı gerçek örnek dosyalarla tek tek dener:

```bash
.venv/bin/python tests/matrix.py
```

Kısayol olmadan denemek için: `python -m whirl --open foto.png`.

Yeni bir dönüştürme aracı eklemek için `whirl/engines/` altına bir `Engine` alt sınıfı yazın,
`whirl/engines/__init__.py` içindeki `ENGINES` listesine ekleyin ve gerçek dosyalı bir test yazın.

## Lisans

[MIT](LICENSE)
