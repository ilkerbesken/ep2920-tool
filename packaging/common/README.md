# packaging/common — ortak girdiler

Tüm formatların (AppImage, deb, rpm, AUR, Flatpak) **yalnızca okuduğu** ortak dosyalar.
Değer kaynağı `metadata.env`'dir; değiştirdikten sonra `./check-consistency.sh` çalıştırın.

| Dosya | Ne |
|---|---|
| `metadata.env` | `APP_NAME`, `APP_ID`, `VERSION`, `RELEASE_DATE`, `RELEASE_EPOCH`, `LICENSE_SPDX`, `MAINTAINER_*`, `HOMEPAGE`, `BUGTRACKER`, `SUMMARY(_TR)`, `DESCRIPTION`. `. metadata.env` ile okunur; her satır `KEY="değer"` |
| `et-2920.sh` | launcher → `PREFIX/bin/et-2920`. `--version`, `--selftest`, `--help`; `ET2920_PYTHON` |
| `install.sh` | kurulum düzeninin tek kaynağı. `--prefix=/usr --destdir=DIR` (veya `PREFIX`/`DESTDIR`) |
| `build-source.sh` | `packaging/dist/et-2920-<VERSION>.tar.gz` (+ `.sha256`) — tekrarlanabilir; stdout'a yalnızca SHA256 satırı |
| `check-consistency.sh` | `packaging/<fmt>/` içindeki sürüm/APP_ID'leri `metadata.env` ile karşılaştırır; uyuşmazlıkta 1 |
| `io.github.ilkerbesken.Et2920.desktop` | masaüstü girdisi (EN + `[tr]`) |
| `io.github.ilkerbesken.Et2920.metainfo.xml` | AppStream 1.0 metaverisi (ekran görüntüsü yok) |
| `io.github.ilkerbesken.Et2920.svg` | ölçeklenebilir simge (üretici logosu içermez) |
| `io.github.ilkerbesken.Et2920.png` | 256×256 simge, SVG'den üretilir |
| `render-icon.sh` | PNG'yi yeniden üretir (rsvg-convert → magick → PyQt6.QtSvg offscreen) |
| `DEPENDENCIES.md` | dağıtım başına bağımlılık eşlemesi, Requires/Recommends kararları |
| `LICENSE` | GPL-3.0 tam metni (FSF kanonik metni; md5 `d32239bcb673463ab874e80d47fae504`) — **yer tutucu karar** |

Kurulum düzeni (`P = DESTDIR + PREFIX`):

```
P/bin/et-2920                                          0755
P/share/et-2920/main.py                                0644
P/share/et-2920/VERSION                                0644
P/share/applications/io.github.ilkerbesken.Et2920.desktop       0644
P/share/icons/hicolor/scalable/apps/io.github.ilkerbesken.Et2920.svg   0644
P/share/icons/hicolor/256x256/apps/io.github.ilkerbesken.Et2920.png   0644
P/share/metainfo/io.github.ilkerbesken.Et2920.metainfo.xml      0644
```

`install.sh` lisans kurmaz, `.pyc` derlemez, simge önbelleği/desktop veritabanı güncellemez.
