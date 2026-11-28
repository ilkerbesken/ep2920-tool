# AppImage (x86_64)

`build.sh`, ortak kaynak arşivinden tek dosyalık bir AppImage üretir:

```
packaging/dist/epson-tool-1.0.0-x86_64.AppImage
```

Sürüm, `APP_ID`, bakımcı ve URL'ler `packaging/common/metadata.env`'den okunur; kurulum düzeni
`packaging/common/install.sh`'ten gelir (dosya listesi bu dizinde çoğaltılmaz). Betik **GUI başlatmaz**;
doğrulama yalnızca statik kontroller, `--appimage-extract` ve `--version`/`--selftest` ile yapılır.

| Dosya | Ne |
|---|---|
| `build.sh` | kaynak arşivi → AppDir → AppImage → doğrulama |
| `helper.py` | `extract-runtime`, `copy-qt-plugins`, `prune-pyqt6`, `bundle-libs` komutları (değiştirilmez) |
| `excludelist` | `bundle-libs` için host'tan beklenen kitaplık kalıpları |

## Kullanım

```sh
chmod +x packaging/appimage/build.sh
./packaging/appimage/build.sh
./packaging/build-all.sh --only appimage
```

Çıktı (isteğe bağlı):

```sh
APPIMAGETOOL=/usr/local/bin/appimagetool ./packaging/appimage/build.sh
APPIMAGE_ARCH=x86_64 ./packaging/appimage/build.sh
APPIMAGE_NO_DOWNLOAD=1 ./packaging/appimage/build.sh
APPIMAGE_KEEP_WORK=1 ./packaging/appimage/build.sh
```

Stdout'a yalnızca `<sha256>  <AppImage-adı>` satırı yazılır; ilerleme ve doğrulama çıktısı stderr'dedir.
Gerekli araç yoksa çıkış kodu **77** (atlandı), hata **1**, başarı **0**.

## Ne yapar

1. `metadata.env`'i source eder; `packaging/common/build-source.sh` ile
   `packaging/dist/epson-tool-<VERSION>.tar.gz` üretir ve stdout SHA'sını arşivle karşılaştırır.
2. Arşivi `packaging/.build/appimage/src/` içine açar; içindeki `install.sh --prefix=/usr
   --destdir=packaging/.build/appimage/appdir` çalıştırır (launcher, `main.py`, `VERSION`, `.desktop`,
   simge, metainfo). Lisansı `usr/share/licenses/epson-tool/LICENSE` altına kopyalar.
3. AppImage köküne `AppRun`, `<APP_ID>.desktop` ve `<APP_ID>.png` koyar. `AppRun` çalışma anında
   `APPDIR`'i bulur, `PATH`/`LD_LIBRARY_PATH`/`PYTHONHOME`/`PYTHONPATH`/`QT_PLUGIN_PATH`/`XDG_DATA_DIRS`
   ayarlar ve ortak launcher'a devreder; GUI'yi doğrudan başlatmaz.
4. Derleme ortamındaki Python 3'ü (`python3`, `stdlib`, `lib-dynload`, `libpython`) ve gerekli modülleri
   gömülür:
   - `PyQt6` → `helper.py prune-pyqt6` ile yalnızca `QtCore`, `QtGui`, `QtWidgets` bağlamaları kalır;
     `uic`/`bindings`/`lupdate`/`.pyi` ve kullanılmayan Qt6 kitaplıkları atılır.
   - `PIL` (varsa `PIL.libs`/`pillow.libs`) gömülür.
   - Qt eklentileri `helper.py copy-qt-plugins` ile izin listesine göre `usr/plugins` altına kopyalanır
     (xcb/wayland/offscreen/minimal, gif/ico/jpeg/svg, svgicon, xdg-desktop-portal).
   - `helper.py bundle-libs --strict`, AppDir'deki tüm ELF dosyalarının `DT_NEEDED` zincirini izler ve
     host'ta çözülen kitaplıkları `usr/lib` içine kopyalar; `excludelist` içindekiler host'tan beklenir.
   - **cups/sane gömülmez**: `cups`, `sane`, `_sane` Python modülleri çalışma anında host site-packages
     üzerinden alınır (`AppRun` bunları `PYTHONPATH`'e ekler). Bu, CUPS/SANE sürücüleri ve
     `/etc/sane.d` yapılandırmasıyla uyum için bilinçli bir tercihtir.
5. `helper.py extract-runtime` ile mevcut `appimagetool` ikilisinin tip 2 runtime'ı ayıklanır; imza ve
   güncelleme bölümleri sıfırlanır. `appimagetool -n --runtime-file ...` AppDir'den AppImage yazar.
   Zaman damgaları `RELEASE_EPOCH` ile sabitlenir; `-n` AppStream denetimini atlar (appstreamcli isteğe
   bağlıdır).
6. Doğrulama: çıktı yeniden `extract-runtime` ile doğrulanır, `appimagetool --appimage-extract` ile açılır;
   paketteki `main.py` = depodaki, `AppRun --version` = `epson-tool <VERSION>`, gömülü Python'un
   `sys.prefix` AppDir içi, `AppRun --selftest` (bilgi amaçlı, GUI'siz) ve isteğe bağlı
   `desktop-file-validate` ile `appstreamcli validate --no-net`. Bu appimagetool sürümünde `-l`
   "To be implemented" döndüğü için liste doğrulaması `--appimage-extract` ile yapılır.

## Araçlar

Derleme ortamı (Ubuntu 24.04 örneği):

```sh
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates curl file tar gzip coreutils findutils binutils \
  python3 python3-pip python3-venv python3-dev \
  python3-pyqt6 python3-pil python3-cups python3-sane \
  libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-randr0 libxcb-render-util0 libxcb-shape0 libxcb-xinerama0 \
  libxkbcommon-x11-0 libgl1 libegl1 libdbus-1-3 libglib2.0-0 \
  desktop-file-utils appstream
python3 -c 'import PyQt6.QtWidgets, PIL, cups, sane'
```

- `appimagetool`: PATH'te, `~/.local/bin/` veya `/usr/local/bin/` altında aranır. Yoksa `curl`/`wget`
  ile bilinen AppImageKit continuous sürümü indirilir ve `--appimage-extract` ile açılır. İndirmeyi
  kapatmak için `APPIMAGE_NO_DOWNLOAD=1`, farklı bir adres için `APPIMAGE_TOOL_URL` kullanılabilir.
- `python3` + `PyQt6.QtWidgets` + `PIL` zorunludur (modüller host'tan AppDir'e kopyalanır); yoksa 77 döner.
- `cups`/`sane` derleme sırasında zorunlu değildir; AppImage çalışma anında host'tan bekler.
- `desktop-file-validate` ve `appstreamcli` yoksa ilgili denetim uyarıyla atlanır.
- `ldd` (binutils) `bundle-libs` için zorunludur; çözülemeyen bağımlılık varsa derleme 1 ile biter.

## Bilinen sınırlamalar

- AppImage, derlendiği makinenin Python sürümünü (şu an 3.14) ve glibc/X11/GL/dbus/glib tabanını
  içerir/bekler. Çok eski dağıtımlarda glibc/GL sürümü yetersizse çalışmaz; AppImage'ı hedef sistemle
  uyumlu bir ortamda derlemek gerekir.
- `cups`, `sane`, `_sane` ve `scanimage`, `lp`, `snmpwalk`, `avahi-browse` host'tan gelir. Bunlar
  kurulu değilse uygulama açılır ama yazdırma/tarama/mürekkep seviyesi işlevleri sınırlıdır; eksik
  `python-sane` açılışta kurulum ekranına yol açabilir.
- `main.py`, `/usr/share/cups/data/testprint` sabit yolunu kullandığı için nozzle kontrol/hizalama
  host'ta bu dosya yoksa çalışmaz (bkz. `common/DEPENDENCIES.md`).
- İmza ve güncelleme bilgisi gömülmez; AppImage delta güncellemesi/zsync üretilmez.
- Çalıştırmak için sistemde FUSE gerekir; FUSE yoksa `--appimage-extract` ile açıp `AppRun` kullanılabilir.
  Bu betik hiçbir koşulda GUI başlatmaz.
- `appimagetool -n` kullanıldığı için AppStream doğrulaması paketleme sırasında yapılmaz; `appstreamcli`
  kuruluysa extracted AppDir üzerinde ayrıca çalıştırılır.
- Bu ortamda `appimagetool` mevcuttur; indirme yolu (GitHub continuous release) ağ erişimi olan CI'da
  doğrulanmalıdır.
