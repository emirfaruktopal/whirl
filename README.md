# Whirl

Dolphin'de dosyaları seçin, **Shift'e dokunun**: imlecin yanında bir format çarkı açılır.
Formatı seçin; dönüştürülmüş dosya orijinalin yanına kaydedilir. Her şey yerelde çalışır,
hiçbir dosya ağa gönderilmez.

Durum: **0.1.0**. Görsel, video, ses ve PDF (ilk sayfa → görsel). KDE Plasma 6 + Dolphin.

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

Gri dilimler eksik bir aracı gösterir ("ffmpeg gerekli" gibi); tıklayınca kurulum komutu bildirilir.
Sekizden çok format varsa "Diğer…" dilimi sonraki sayfaya geçer.

Seçimden sonra çark açık kalır: seçilen dilim içten dışa ilerlemeyle dolar, ortada yüzde
görünür; bitince ✓ gösterip kapanır (hatada dilim kırmızı olur). Uzun bir işte Esc ya da bir
tıklama çarkı gizler; dönüşüm arka planda sürer ve ilerleme/iptal penceresi açılır.

Bildirimde **Aç**, **Klasörde göster** ve **Geri al** (çıktıyı çöpe taşır) bulunur.

## Nasıl çalışır

Wayland'da uygulamalar küresel klavyeyi ve başka uygulamaların seçimini göremez. Whirl bu yüzden:

- **KWin betiği** (`whirl/kwin/whirl.js`) ile KDE'nin kısayol servisine tek başına "Shift"
  kısayolu kaydeder. KWin, Shift'e dokunulduğunda etkin pencereyi ve imleç konumunu D-Bus ile
  Whirl'e bildirir. Etkin pencere Dolphin değilse hiçbir şey olmaz.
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
sudo pacman -S --needed pyside6 wl-clipboard imagemagick ffmpeg librsvg ghostscript libnotify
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

Kısayol olmadan denemek için: `python -m whirl --open foto.png`.

Yeni bir dönüştürme aracı eklemek için `whirl/engines/` altına bir `Engine` alt sınıfı yazın,
`whirl/engines/__init__.py` içindeki `ENGINES` listesine ekleyin ve gerçek dosyalı bir test yazın.

## Lisans

[MIT](LICENSE)
