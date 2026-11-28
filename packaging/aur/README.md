# Arch Linux / AUR paketi

| Dosya | Ne |
|---|---|
| `PKGBUILD` | **AUR'a gönderilecek asıl dosya.** Kaynak: GitHub etiket arşivi `v$pkgver` |
| `.SRCINFO` | `makepkg --printsrcinfo` çıktısı (`build.sh` yeniler; AUR zorunlu kılar) |
| `build.sh` | yerel/CI derleme: türetilmiş PKGBUILD + `makepkg` → `packaging/dist/` |
| `publish.sh` | PKGBUILD + .SRCINFO'yu `ssh://aur@aur.archlinux.org/epson-tool.git`'e iter (yalnızca anahtar varsa) |

Çıktı: `packaging/dist/epson-tool-<pkgver>-<pkgrel>-any.pkg.tar.zst`

## Tasarım

- `source=("$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/v$pkgver.tar.gz")` — GitHub etiket arşivi açıldığında
  kök dizin `epson-tool-$pkgver/`, içinde `main.py` + `packaging/common/`: yerel `common/build-source.sh` arşiviyle
  **aynı yerleşim** (GitHub arşivi deponun tamamını içerir, fazlası zararsızdır).
- `package()`: `sh packaging/common/install.sh --prefix=/usr --destdir="$pkgdir"` +
  `install -Dm644 packaging/common/LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"`.
- `check()`: `desktop-file-validate`, `appstreamcli validate --no-net` (kaynak dosyalar) ve geçici bir köke
  kurup `epson-tool --version` denetimi. `checkdepends=(desktop-file-utils appstream)`.
- `arch=('any')`, `license=('GPL-3.0-or-later')` (SPDX).
- Bağımlılıklar (`common/DEPENDENCIES.md`):
  - `depends=(python python-pyqt6 python-pillow python-pycups python-sane)` — `python-sane` API'si kullanılmasa da
    zorunlu (yoksa açılışta kurulum ekranı çıkar).
  - `optdepends`: `sane` (scanimage; zaten `python-sane` → `sane` ile gelir), `sane-airscan` (eSCL/WSD),
    `net-snmp` (mürekkep seviyesi), `avahi` (IP bulma), `cups` (`lp` + yerel sunucu), `libcupsfilters`
    (`/usr/share/cups/data/testprint`). Not: Arch'ta `sane` zaten `net-snmp` ve `avahi`'yi, `cups` da
    `cups-filters`'ı (→ `libcupsfilters`) çeker; listeler özelliğin neye bağlı olduğunu belgelemek içindir.

### `sha256sums=('SKIP')` neden geçici?

`v<VERSION>` etiketi GitHub'da henüz yok; etiket arşivinin baytları (GitHub'ın ürettiği tar.gz) ancak etiket
itildikten sonra bilinir. Yerel `build-source.sh` arşivinin SHA'sı **kullanılamaz** (GitHub arşivi deponun
tamamını içerir ve farklı sıkıştırılır). `SKIP`, AUR'da sürümlü (VCS olmayan) bir kaynak için **kabul edilmez**
sayılır: bütünlük denetimi yapılmaz, kullanıcılar/AUR moderatörleri işaretler. Bu yüzden:

```sh
# v<VERSION> etiketi GitHub'a itildikten sonra (Arch, kök olmayan kullanıcı, pacman-contrib kurulu):
cd packaging/aur
updpkgsums                              # etiket arşivini indirir, sha256sums'ı yazar
makepkg --printsrcinfo > .SRCINFO
```

`publish.sh` bunu otomatik yapar ve `SKIP` ile göndermeyi **reddeder** (`AUR_ALLOW_SKIP=1` ile aşılabilir —
önerilmez). Gerçek değer bulunduktan sonra depodaki `PKGBUILD`'e de işleyin.

## Kullanım

```sh
./packaging/aur/build.sh                 # paket üret + doğrula + .SRCINFO yenile
./packaging/build-all.sh --only aur
```

`build.sh` adımları:

1. `PKGBUILD` denetimi: `bash -n`, `pkgname` = `APP_NAME`, `pkgver` = `metadata.env` `VERSION` (değilse hata).
2. `common/build-source.sh` → yerel arşiv + SHA256.
3. **Türetilmiş PKGBUILD** (`packaging/.build/aur/pkgbuild/PKGBUILD`, asıl dosyaya dokunmadan `sed`):
   `source=("$pkgname-$pkgver.tar.gz")` (yerel arşiv kopyalanır) ve `sha256sums=('<gerçek SHA>')`.
   Bu yüzden asıl PKGBUILD'de `source=(...)` ve `sha256sums=(...)` **tek satır** kalmalıdır.
4. `makepkg --force --cleanbuild --noconfirm --check` (`PKGDEST/SRCDEST/BUILDDIR` = `packaging/.build/aur/…`,
   `SOURCE_DATE_EPOCH = RELEASE_EPOCH`, `PACKAGER` = metadata.env bakımcısı). `pacman -T` eksik bağımlılık
   bildirirse `--nodeps`; `desktop-file-validate`/`appstreamcli` yoksa `--nocheck` (uyarıyla).
5. Doğrulama: `pacman -Qip` (Name/Version/Architecture/Licenses/Depends), `bsdtar -tvf` (dosya listesi + modlar,
   tüm girdiler `root root`), paket açılıp `main.py`/`LICENSE` karşılaştırması, `usr/bin/epson-tool --version`,
   `desktop-file-validate` + `appstreamcli validate --no-net` (paket içi kopyalar), bilgi amaçlı `--selftest`;
   `namcap` kuruluysa (ölümcül değil).
6. `makepkg --printsrcinfo` (asıl PKGBUILD'den) → `packaging/aur/.SRCINFO` (değiştiyse yazılır).

Kurulum (yerelde): `sudo pacman -U packaging/dist/epson-tool-<pkgver>-1-any.pkg.tar.zst`

## Yayın: `publish.sh`

```sh
AUR_SSH_PRIVATE_KEY=~/.ssh/aur ./packaging/aur/publish.sh --dry-run   # hazırla, commit'i göster, push etme
AUR_SSH_PRIVATE_KEY=~/.ssh/aur ./packaging/aur/publish.sh             # gerçekten it
```

- `AUR_SSH_PRIVATE_KEY` (dosya yolu ya da içerik) **yoksa 77** ile çıkar; hiçbir ağ işlemi yapmaz.
- AUR ana makine anahtarı `ssh-keyscan` ile alınır ve AUR'un yayımladığı Ed25519 parmak iziyle
  (`SHA256:RFzBCUItH9LZS0cKB5UE6ceAYhBD5C8GeOBip8Z11+4`) doğrulanır; ya da `AUR_KNOWN_HOSTS` verilir.
- AUR deposu geçici dizine klonlanır, `PKGBUILD` kopyalanır, gerekirse `updpkgsums` + arşiv yerleşimi denetimi +
  `makepkg --verifysource`, `.SRCINFO` üretilir, bakımcı adına commit edilip `HEAD:master`'a itilir.
- Ön koşul: AUR hesabı + hesaba eklenmiş SSH genel anahtarı; GitHub'da `v<VERSION>` etiketi.
- **Bu betik geliştirme ortamında hiç çalıştırılmadı** (yalnızca `bash -n`).

**AUR ad durumu (2026-11-28, salt-okunur RPC):** `epson-tool` adı **boş** —
`https://aur.archlinux.org/rpc/v5/info?arg[]=epson-tool` → `resultcount: 0`; `search/epson-tool?by=name` ve
`by=provides` → 0; resmî depolarda da yok (`pacman -Ss '^epson-tool$'`).

## CI ön koşulları

- Konteyner: **`archlinux:base-devel`** (makepkg, fakeroot, bsdtar, zstd, GNU tar içerir).
- **makepkg kökü reddeder** → CI'da ayrı kullanıcı:

```sh
pacman -Syu --noconfirm --needed desktop-file-utils appstream git openssh pacman-contrib
useradd -m builder
chown -R builder: "$GITHUB_WORKSPACE"
sudo -u builder env CI=true ./packaging/aur/build.sh
# yayın (yalnızca secret varsa):
sudo -u builder env AUR_SSH_PRIVATE_KEY="$AUR_SSH_PRIVATE_KEY" ./packaging/aur/publish.sh
```

- İsteğe bağlı: `python python-pyqt6 python-pillow python-pycups python-sane` kurulursa `--nodeps` gerekmez ve
  `--selftest` `OK` verir; `namcap` kurulursa çalıştırılır.
- `publish.sh` için: `git openssh pacman-contrib` (updpkgsums) ve GitHub'a/AUR'a ağ erişimi.

## Bilinen sınırlamalar

- `namcap` bu makinede yok → çalıştırılmadı. Olası bulgu: `hicolor-icon-theme` bağımlılığı önerisi
  (DEPENDENCIES.md'ye uyularak eklenmedi; `cups`/Qt yığını genelde zaten çeker).
- Asıl PKGBUILD'in GitHub kaynağıyla derlenmesi (etiket yok) doğrulanamadı; yerel derleme aynı yerleşimli
  build-source arşiviyle yapıldı.
