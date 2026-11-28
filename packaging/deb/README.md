# Debian / Ubuntu paketi (.deb)

`build.sh`, ortak kaynak arşivinden **Architecture: all** bir ikili paket üretir:

```
packaging/dist/epson-tool_<VERSION>-<DEB_REVISION>_all.deb     (varsayılan revizyon: 1)
```

Sürüm, bakımcı, ana sayfa, özet ve açıklama `packaging/common/metadata.env`'den okunur; kurulum düzeni
`packaging/common/install.sh`'ten gelir (bu dizinde dosya listesi çoğaltılmaz).

## Kullanım

```sh
./packaging/deb/build.sh                     # paketi üret + doğrula
DEB_REVISION=2 ./packaging/deb/build.sh      # Debian revizyonunu artır (epson-tool_<VERSION>-2_all.deb)
DEB_FORCE_MANUAL=1 ./packaging/deb/build.sh  # dpkg-deb olsa bile elle (ar + tar) üret
./packaging/build-all.sh --only deb          # toplu betik üzerinden
```

Kurulum (hedef sistemde, bu betik yapmaz):

```sh
sudo apt install ./packaging/dist/epson-tool_<VERSION>-1_all.deb
```

Stdout'a yalnızca `<sha256>  <deb-adı>` satırı yazılır; ilerleme ve doğrulama çıktısı stderr'dedir.
Gerekli araç yoksa çıkış kodu **77** (atlandı), hata **1**.

## Ne yapar

1. `packaging/common/build-source.sh` ile `packaging/dist/epson-tool-<VERSION>.tar.gz` üretir (tekrarlanabilir).
2. Arşivi `packaging/.build/deb/src/` altına açar, içindeki `install.sh --prefix=/usr --destdir=packaging/.build/deb/pkgroot` çalıştırır.
3. Debian'a özgü dosyaları ekler:
   - `/usr/share/doc/epson-tool/copyright` — DEP-5 biçimi, `License: GPL-3+`; tam metin yerine Debian
     geleneği gereği `/usr/share/common-licenses/GPL-3` referansı (lisans `common/LICENSE` ile denetlenir).
   - `/usr/share/doc/epson-tool/changelog.Debian.gz` — `metadata.env`'den üretilir (`gzip -9n`).
   - `/usr/share/lintian/overrides/epson-tool` — `main.py` `#!` satırı içerdiği hâlde bilinçli olarak 0644
     (launcher `python3 main.py` ile çalıştırır) → `script-not-executable` bastırılır.
4. `DEBIAN/control` (aşağıda), `DEBIAN/md5sums` ve `Installed-Size` (dpkg-gencontrol yöntemi) üretir.
5. Paketler:
   - `dpkg-deb` varsa: `SOURCE_DATE_EPOCH=<RELEASE_EPOCH> dpkg-deb --root-owner-group -Zxz --build`.
   - Yoksa **elle**: `debian-binary` (`2.0`) + `control.tar.xz` + `data.tar.xz`; tar girdileri `root:root`
     (uid/gid 0), tüm mtime'lar `RELEASE_EPOCH`, `--sort=name`, `xz -6 --threads=1`; ar kabı dpkg-deb ile aynı
     biçimde (60 baytlık başlık, ad sonunda `/` yok, mod `100644`) bash ile yazılır. Çıktı tekrarlanabilir.
6. Doğrular: ar üye sırası, `debian-binary`, control/data tar içerikleri, sahip/mod, `md5sum -c`, paketteki
   `main.py` = depodaki, `desktop-file-validate` ve `appstreamcli validate --no-net` (paket içindeki
   kopyalar), `usr/bin/epson-tool --version` (+ bilgi amaçlı `--selftest`); `dpkg-deb --info/--contents` ve
   `lintian` kuruluysa onlar da çalışır (lintian bulguları ölümcül değildir).

### DEBIAN/control

| Alan | Değer | Kaynak |
|---|---|---|
| Package / Version | `epson-tool` / `<VERSION>-<DEB_REVISION>` | metadata.env |
| Architecture | `all` | saf Python |
| Maintainer / Homepage | metadata.env | |
| Depends | `python3, python3-pyqt6, python3-pil, python3-cups, python3-sane` | DEPENDENCIES.md §2 "Requires" |
| Recommends | `sane-utils, snmp, avahi-utils, cups-client, cups-filters \| libcupsfilters2-common, sane-airscan` | DEPENDENCIES.md §2/§3 |
| Suggests | `cups` | yazıcı başka makinedeki CUPS'a bağlı olabilir |
| Section / Priority | `graphics` / `optional` | `.desktop` ana kategorisi Graphics |

`python3-sane` API'si kullanılmasa da zorunludur: yoksa uygulama açılışta Arch'a özgü `pkexec pacman` kurulum
ekranı gösterir (bkz. `common/DEPENDENCIES.md`). Bakımcı betiği (postinst vb.) yoktur: simge önbelleği ve
desktop veritabanı dpkg tetikleyicileriyle güncellenir; `.pyc` derlenmez (`main.py` doğrudan çalıştırılır).

## CI ön koşulları

- Konteyner: **`debian:stable`** (Ubuntu 24.04+ de olur).
- Paketler: `dpkg-dev fakeroot xz-utils` (dpkg-deb, ar/binutils, xz) + `desktop-file-utils appstream`
  (doğrulama) + `tar gzip coreutils findutils` (temel imajda var). İsteğe bağlı: `lintian`,
  `libarchive-tools` (bsdtar listesi), `python3 python3-pyqt6 python3-pil python3-cups python3-sane`
  (`--selftest` için; yoksa yalnızca uyarı).
- Kök olarak çalışabilir (`dpkg-deb --root-owner-group` sahipliği kendisi ayarlar; fakeroot gerekmez ama
  `dpkg-dev` ile birlikte gelir).

```sh
apt-get update
apt-get install -y --no-install-recommends dpkg-dev fakeroot xz-utils desktop-file-utils appstream
CI=true ./packaging/deb/build.sh
```

`desktop-file-validate`/`appstreamcli` yoksa ilgili doğrulama uyarıyla atlanır; `ar` ve `bsdtar`'ın ikisi de
yoksa paket doğrulanamayacağı için 77 döner.

## Bilinen sınırlamalar

- Debian kaynak paketi (`debian/` ağacı, `dpkg-buildpackage`) **yazılmadı**; yalnızca ikili `.deb` üretilir.
  Resmî Debian/PPA gönderimi için ayrı bir `debian/` ağacı gerekir.
- `lintian` beklenen bulgular: `no-manual-page` (usr/bin/epson-tool için man sayfası yok, uyarı).
- Bu makinede `dpkg-deb`/`lintian` yok; `.deb` elle üretilip ar/tar/md5 düzeyinde doğrulandı, **kurulum
  denenmedi**. `dpkg-deb` yolu CI'da doğrulanacak.
- Ubuntu'da `/usr/share/cups/data/testprint` dosyasının paketi doğrulanmadı (Debian ile aynı olması bekleniyor).
