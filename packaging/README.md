# epson-tool paketleme

`epson-tool` tek dosyalık bir PyQt6 uygulamasıdır (`main.py`). Bu dizin, uygulamayı **main.py'ye dokunmadan**
AppImage, deb, rpm, AUR ve Flatpak olarak paketlemek için gereken her şeyi içerir.

> "Epson" ve "EcoTank" Seiko Epson Corporation'ın ticari markalarıdır. Bu proje resmi değildir; paketlerde
> "unofficial" ibaresi kullanılır ve üretici logosu kullanılmaz.

## Formatlar

| Format | Dizin | Derleme komutu | Beklenen çıktı (`packaging/dist/`) |
|---|---|---|---|
| Kaynak arşivi | `common/` | `./packaging/common/build-source.sh` | `epson-tool-1.0.0.tar.gz` (+ `.sha256`) |
| AppImage | `appimage/` | `./packaging/appimage/build.sh` | `epson-tool-1.0.0-x86_64.AppImage` (paket tamamlanınca doldurulacak) |
| Debian/Ubuntu | `deb/` | `./packaging/deb/build.sh` | `epson-tool_1.0.0-1_all.deb` (paket tamamlanınca doldurulacak) |
| Fedora/openSUSE | `rpm/` | `./packaging/rpm/build.sh` | `epson-tool-1.0.0-1.noarch.rpm` (paket tamamlanınca doldurulacak) |
| Arch (AUR) | `aur/` | `./packaging/aur/build.sh` | `epson-tool-1.0.0-1-any.pkg.tar.zst` (paket tamamlanınca doldurulacak) |
| Flatpak | `flatpak/` | `./packaging/flatpak/build.sh` | `io.github.ilkerbesken.Ep2920Tool.flatpak` (paket tamamlanınca doldurulacak) |

Hepsi birden:

```sh
./packaging/build-all.sh                  # source + tüm formatlar + tutarlılık denetimi
./packaging/build-all.sh --only deb,rpm   # yalnızca seçilenler (source adımı yine çalışır)
./packaging/build-all.sh --skip-source --no-check
```

Her `build.sh` gereken araç yoksa **77** ile çıkar; `build-all.sh` bunu `ATLANDI`, diğer sıfır olmayan kodları
`BAŞARISIZ`, bulunmayan `build.sh`'ları `yok` olarak gösterir ve sonda özet tablo basar. Herhangi bir adım
`BAŞARISIZ` ise çıkış kodu 1'dir.

Geçici derleme dizinleri: `packaging/.build/<format>/`. Artefaktlar: `packaging/dist/`.

## Ortak girdiler (`packaging/common/`)

Ayrıntılı envanter: [common/README.md](common/README.md). Bağımlılıklar: [common/DEPENDENCIES.md](common/DEPENDENCIES.md).

- `metadata.env` — tüm değerlerin tek kaynağı (APP_ID, VERSION, lisans, bakımcı, URL'ler, özet/açıklama).
- `epson-tool.sh` — launcher; `main.py`'yi `../share/epson-tool/main.py` (yoksa `/usr/share/epson-tool/main.py`)
  konumunda bulur, `EPSON_TOOL_PYTHON` (varsayılan `python3`) ile çalıştırır.
  `epson-tool --version` → `epson-tool 1.0.0`; `epson-tool --selftest` → GUI açmadan
  `PyQt6.QtWidgets`, `PIL`, `cups`, `sane` içe aktarmayı dener, hepsi varsa `OK` (çıkış 0), yoksa eksikleri
  stderr'e yazar ve `FAIL` (çıkış 1).
- `<APP_ID>.desktop`, `<APP_ID>.metainfo.xml`, `<APP_ID>.svg`, `<APP_ID>.png` (256×256, `render-icon.sh` ile).
- `LICENSE` — GPL-3.0 tam metni (bkz. onay bekleyen kararlar).

### Kaynak arşivi: `build-source.sh`

```sh
./packaging/common/build-source.sh            # arşiv + .sha256 + kurulum doğrulaması
./packaging/common/build-source.sh --no-verify
sha=$(./packaging/common/build-source.sh | cut -d' ' -f1)   # stdout'ta yalnızca SHA256 satırı
```

- Kök dizin `epson-tool-<VERSION>/`; içerik **yalnızca** `main.py` + `packaging/common/`.
- Tekrarlanabilir: GNU tar `--sort=name --owner=0 --group=0 --numeric-owner --mtime=@RELEASE_EPOCH`,
  normalleştirilmiş izinler, `gzip -n`. Aynı girdilerden her seferinde aynı SHA256.
- Doğrulama adımı arşivi geçici dizine açar, içindeki `install.sh`'i `--prefix=/usr --destdir=<geçici>` ile
  çalıştırır, dosya listesi + modları ve `epson-tool --version` çıktısını denetler.

### Kurulum: `install.sh`

```sh
./packaging/common/install.sh --prefix=/usr --destdir="$pkgdir"     # paketleyiciler
PREFIX=/usr/local ./packaging/common/install.sh                        # doğrudan (yetki gerekebilir)
```

Arşivden kullanım: `tar xf epson-tool-1.0.0.tar.gz && epson-tool-1.0.0/packaging/common/install.sh ...`
(`main.py` betiğe göre `../../main.py` konumunda aranır; depo ve arşiv aynı yerleşimi kullanır).

Kurulan dosyalar: `bin/epson-tool` (755), `share/epson-tool/{main.py,VERSION}` (644),
`share/applications/<APP_ID>.desktop`, `share/icons/hicolor/{scalable,256x256}/apps/<APP_ID>.{svg,png}`,
`share/metainfo/<APP_ID>.metainfo.xml` (644). Lisans **kurulmaz** — her format kendi geleneğiyle
`packaging/common/LICENSE`'tan kurar. `.pyc` derlenmez.

### Tutarlılık: `check-consistency.sh`

`packaging/<fmt>/` altındaki dosyalarda geçen sürüm (`pkgver=`, `Version:`, `epson-tool-X.Y.Z` adları,
`<release version>`, changelog ilk girdisi …) ve `*.Ep2920Tool` kimliklerini `metadata.env` ile karşılaştırır;
bulunmayan format dizinlerini atlar; uyuşmazlıkta 1 döner. `main.py` içindeki `v1.0.0` etiketi farklıysa uyarır.

## Ön koşul araçlar

| Adım | Araçlar |
|---|---|
| Ortak (source/install) | POSIX `sh`, GNU `tar` (≥ 1.28, `--sort`), `gzip`, `sha256sum`, coreutils `install`, `find`, `awk` |
| Simge yeniden üretimi | `rsvg-convert` **veya** `magick` **veya** `python3` + `PyQt6.QtSvg` |
| Doğrulama | `desktop-file-validate`, `appstreamcli` (`validate --no-net`), isteğe bağlı `shellcheck` |
| AppImage | bkz. [appimage/README.md](appimage/README.md) |
| deb | bkz. [deb/README.md](deb/README.md) |
| rpm | bkz. [rpm/README.md](rpm/README.md) |
| AUR | bkz. [aur/README.md](aur/README.md) |
| Flatpak | bkz. [flatpak/README.md](flatpak/README.md) |

## Onay bekleyen kararlar

APP_ID ve repo URL'si kullanıcı tarafından onaylandı; diğer değerler **yer tutucudur**, yayımlamadan
önce kullanıcı onaylamalıdır. Değiştirmek için
`common/metadata.env`'i düzenleyin; APP_ID değişirse `common/` içindeki `<APP_ID>.*` dosyalarının adları ve
içerikleri de değişmeli, ardından `common/check-consistency.sh` çalıştırılmalı.

| Alan | Şu anki değer | Not |
|---|---|---|
| APP_ID | `io.github.ilkerbesken.Ep2920Tool` | kullanıcı onayıyla güncellendi (GitHub kullanıcı adı) |
| Sürüm | `1.0.0` (yayın tarihi 2026-11-28) | main.py'de sürüm sabiti yok; arayüzde "v1.0.0" etiketi var |
| Lisans | `GPL-3.0-or-later` | depoda lisans yoktu; PyQt6 GPLv3 olduğu için seçildi. `common/LICENSE` FSF kanonik GPLv3 metnidir (`/usr/share/licenses/common/GPL3/license.txt` bu sistemde bulunmadığından aynı md5'li sistem kopyasından alındı). main.py'ye lisans başlığı eklenmedi |
| Bakımcı | `Ilker Besken <ilkerbesken@gmail.com>` | e-postadan türetildi |
| Homepage / bugtracker | `https://github.com/ilkerbesken/ep2920-tool` (`/issues`) | kullanıcı onayıyla güncellendi (public repo) |

## Format başına ayrıntılar

- **AppImage** — [appimage/README.md](appimage/README.md)
- **Debian/Ubuntu (.deb)** — [deb/README.md](deb/README.md)
- **Fedora/openSUSE (.rpm)** — [rpm/README.md](rpm/README.md)
- **Arch Linux (AUR)** — [aur/README.md](aur/README.md)
- **Flatpak** — [flatpak/README.md](flatpak/README.md)
