#!/usr/bin/env bash
# epson-tool — Arch Linux paketi (AUR PKGBUILD'inden) YEREL olarak üretir:
#   packaging/dist/<APP_NAME>-<pkgver>-<pkgrel>-any.pkg.tar.zst
# ve packaging/aur/.SRCINFO'yu (makepkg --printsrcinfo) günceller.
#
# Asıl PKGBUILD (packaging/aur/PKGBUILD, AUR'a gönderilen) GitHub etiket arşivini kaynak alır.
# Etiket henüz olmadığından (ve internet indirmesi yapılmadığından) bu betik, asıl PKGBUILD'e
# DOKUNMADAN packaging/.build/aur/pkgbuild/ içinde türetilmiş bir kopya oluşturur (sed):
#   source=(...)      -> source=("$pkgname-$pkgver.tar.gz")   (build-source.sh arşivi, aynı yerleşim)
#   sha256sums=(...)  -> build-source.sh'in verdiği gerçek SHA256
# ve makepkg ile paketi gerçekten üretir; çıktıyı pacman -Qip ve bsdtar -tvf ile doğrular.
#
# Ortam: CI=true (etkileşimsiz, renksiz). makepkg kök olarak ÇALIŞMAZ (CI'da 'builder' kullanıcısı).
# Bağımlılıklar kurulu değilse makepkg --nodeps ile çağrılır (sudo/pacman -S YOK);
# desktop-file-validate/appstreamcli yoksa check() atlanır (--nocheck).
# Çıkış kodları: 0 başarı, 1 hata, 77 gerekli araç yok (atlandı).

set -euo pipefail
export LC_ALL=C
umask 022

log()  { printf '[aur] %s\n' "$*" >&2; }
warn() { printf '[aur] UYARI: %s\n' "$*" >&2; }
die()  { printf '[aur] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[aur] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
repo_root=$(cd -- "$pkg_dir/.." && pwd -P)
common=$pkg_dir/common
dist=$pkg_dir/dist
work=$pkg_dir/.build/aur
pkgbuild=$script_dir/PKGBUILD

[ -r "$common/metadata.env" ] || die "metadata.env bulunamadı: $common/metadata.env"
# shellcheck source=../common/metadata.env
. "$common/metadata.env"
case ${RELEASE_EPOCH:-} in ''|*[!0-9]*) die "metadata.env içinde geçerli RELEASE_EPOCH yok" ;; esac

# ---------------------------------------------------------------- araçlar
have makepkg  || skip "makepkg bulunamadı (Arch Linux: pacman paketi; CI: archlinux:base-devel)"
have fakeroot || skip "fakeroot bulunamadı (base-devel)"
have bsdtar   || skip "bsdtar bulunamadı (libarchive)"
have zstd     || skip "zstd bulunamadı (.pkg.tar.zst sıkıştırması)"
have tar      || skip "tar bulunamadı (GNU tar gerekli)"
tar --version 2>/dev/null | head -n 1 | grep -q 'GNU tar' || skip "GNU tar gerekli (build-source.sh)"
have gzip     || skip "gzip bulunamadı"
if [ "$(id -u)" -eq 0 ]; then
    die "makepkg kök (root) olarak çalışmaz. CI'da ayrı bir kullanıcıyla çalıştırın, ör.:
       useradd -m builder && chown -R builder: \"\$GITHUB_WORKSPACE\" && sudo -u builder CI=true $0"
fi

# ---------------------------------------------------------------- PKGBUILD denetimi
[ -f "$pkgbuild" ] || die "PKGBUILD bulunamadı: $pkgbuild"
bash -n "$pkgbuild" || die "PKGBUILD sözdizimi hatalı (bash -n)"
pb_var() { sed -n "s/^$1=['\"]\{0,1\}\([^'\"]*\)['\"]\{0,1\}[[:space:]]*\$/\1/p" "$pkgbuild" | head -n 1; }
pkgver=$(pb_var pkgver)
pkgrel=$(pb_var pkgrel)
pkgname=$(pb_var pkgname)
[ "$pkgname" = "$APP_NAME" ] || die "PKGBUILD pkgname=$pkgname, metadata.env APP_NAME=$APP_NAME"
[ "$pkgver" = "$VERSION" ] \
    || die "PKGBUILD pkgver=$pkgver, metadata.env VERSION=$VERSION — PKGBUILD'de pkgver'i güncelleyin, pkgrel=1 yapın, ardından bu betiği çalıştırın (.SRCINFO yenilenir)"
case $pkgrel in ''|*[!0-9.]*) die "PKGBUILD pkgrel geçersiz: '$pkgrel'" ;; esac
pkgfile_name=$APP_NAME-$pkgver-$pkgrel-any.pkg.tar.zst

# ---------------------------------------------------------------- 1) kaynak arşivi
sha_line=$("$common/build-source.sh") || die "build-source.sh başarısız oldu"
sha=${sha_line%% *}
tarball=$dist/$APP_NAME-$VERSION.tar.gz
[ -f "$tarball" ] || die "kaynak arşivi bulunamadı: $tarball"
[ "$(sha256sum "$tarball" | cut -d' ' -f1)" = "$sha" ] || die "build-source SHA arşivle uyuşmuyor"
log "kaynak: $(basename -- "$tarball") sha256=$sha"

# ---------------------------------------------------------------- 2) türetilmiş PKGBUILD
rm -rf -- "$work"
mkdir -p -- "$work/pkgbuild" "$work/src" "$work/build" "$work/out" "$work/verify"
cp -- "$tarball" "$work/pkgbuild/"
derived=$work/pkgbuild/PKGBUILD
# shellcheck disable=SC2016  # $pkgname/$pkgver PKGBUILD'de genişler
sed -e '1i # TÜRETİLMİŞ KOPYA (packaging/aur/build.sh): yerel build-source.sh arşivi + gerçek sha256. AUR'"'"'a GÖNDERMEYİN.' \
    -e 's|^source=(.*)$|source=("$pkgname-$pkgver.tar.gz")|' \
    -e "s|^sha256sums=(.*)\$|sha256sums=('$sha')|" \
    "$pkgbuild" > "$derived"
# shellcheck disable=SC2016
grep -qxF 'source=("$pkgname-$pkgver.tar.gz")' "$derived" || die "türetilmiş PKGBUILD: source satırı değiştirilemedi (PKGBUILD'de source=(...) tek satır olmalı)"
grep -qxF "sha256sums=('$sha')" "$derived" || die "türetilmiş PKGBUILD: sha256sums satırı değiştirilemedi (tek satır olmalı)"
bash -n "$derived" || die "türetilmiş PKGBUILD sözdizimi hatalı"
log "türetilmiş PKGBUILD: $derived"
diff -u "$pkgbuild" "$derived" >&2 || true

# ---------------------------------------------------------------- 3) makepkg
mapfile -t alldeps < <(bash -c 'source "$1" >/dev/null 2>&1; printf "%s\n" "${depends[@]}" "${checkdepends[@]}"' _ "$derived")
args=(--force --cleanbuild --noconfirm)
if [ "${CI:-}" = true ] || [ ! -t 2 ]; then args+=(--nocolor --noprogressbar); fi
missing=
if have pacman; then
    missing=$(pacman -T "${alldeps[@]}" 2>/dev/null || true)
else
    missing="(pacman yok, denetlenemedi)"
fi
if [ -n "$missing" ]; then
    warn "kurulu olmayan bağımlılıklar: ${missing//$'\n'/ } — makepkg --nodeps ile çalıştırılıyor"
    args+=(--nodeps)
fi
if have desktop-file-validate && have appstreamcli; then
    args+=(--check)
else
    warn "desktop-file-validate/appstreamcli yok: check() atlanıyor (--nocheck)"
    args+=(--nocheck)
fi

mk_env=(
    PKGDEST="$work/out"
    SRCDEST="$work/src"
    SRCPKGDEST="$work/out"
    LOGDEST="$work"
    BUILDDIR="$work/build"
    PKGEXT=.pkg.tar.zst
    PACKAGER="$MAINTAINER_NAME <$MAINTAINER_EMAIL>"
    SOURCE_DATE_EPOCH="$RELEASE_EPOCH"
)
log "makepkg ${args[*]}"
(cd "$work/pkgbuild" && env "${mk_env[@]}" makepkg "${args[@]}") >&2 || die "makepkg başarısız oldu"

built=$work/out/$pkgfile_name
[ -f "$built" ] || { ls -l "$work/out" >&2 || true; die "beklenen paket bulunamadı: $built"; }
mkdir -p -- "$dist"
cp -f -- "$built" "$dist/$pkgfile_name.tmp.$$"
chmod 0644 "$dist/$pkgfile_name.tmp.$$"
mv -f -- "$dist/$pkgfile_name.tmp.$$" "$dist/$pkgfile_name"
pkg=$dist/$pkgfile_name
log "üretildi: $pkg"

# ---------------------------------------------------------------- 4) doğrulama
if have pacman; then
    info=$(pacman -Qip "$pkg") || die "pacman -Qip başarısız"
    printf '%s\n' "$info" >&2
    field() { printf '%s\n' "$info" | sed -n "s/^$1[[:space:]]*: //p" | sed 's/[[:space:]]*$//'; }
    [ "$(field Name)" = "$APP_NAME" ]                || die "pacman -Qip: Name beklenmedik"
    [ "$(field Version)" = "$pkgver-$pkgrel" ]       || die "pacman -Qip: Version beklenmedik"
    [ "$(field Architecture)" = any ]                || die "pacman -Qip: Architecture any değil"
    [ "$(field Licenses)" = "$LICENSE_SPDX" ]        || die "pacman -Qip: Licenses beklenmedik"
    [ "$(field 'Depends On' | tr -s ' ')" = "python python-pyqt6 python-pillow python-pycups python-sane" ] \
        || die "pacman -Qip: Depends On beklenmedik: $(field 'Depends On')"
else
    warn "pacman yok: -Qip atlandı"
fi

listing=$(bsdtar -tvf "$pkg") || die "bsdtar -tvf başarısız"
printf '%s\n' "$listing" >&2
bad_owner=$(printf '%s\n' "$listing" | awk '$3 != "root" || $4 != "root"')
[ -z "$bad_owner" ] || die "root:root olmayan girdiler:
$bad_owner"
got=$(printf '%s\n' "$listing" | awk '$1 ~ /^-/ { print $1, $NF }' | sort -k2)
exp=$(printf '%s\n' \
    "-rw-r--r-- .BUILDINFO" \
    "-rw-r--r-- .MTREE" \
    "-rw-r--r-- .PKGINFO" \
    "-rwxr-xr-x usr/bin/$APP_NAME" \
    "-rw-r--r-- usr/share/applications/$APP_ID.desktop" \
    "-rw-r--r-- usr/share/$APP_NAME/VERSION" \
    "-rw-r--r-- usr/share/$APP_NAME/main.py" \
    "-rw-r--r-- usr/share/icons/hicolor/256x256/apps/$APP_ID.png" \
    "-rw-r--r-- usr/share/icons/hicolor/scalable/apps/$APP_ID.svg" \
    "-rw-r--r-- usr/share/licenses/$APP_NAME/LICENSE" \
    "-rw-r--r-- usr/share/metainfo/$APP_ID.metainfo.xml" | sort -k2)
if [ "$got" != "$exp" ]; then
    printf 'beklenen:\n%s\nbulunan:\n%s\n' "$exp" "$got" >&2
    die "paket dosya listesi/modları beklenenle uyuşmuyor"
fi
log "bsdtar: dosya listesi, modlar ve root:root sahiplik beklendiği gibi"

v=$work/verify
bsdtar -C "$v" -xf "$pkg"
cmp -s "$repo_root/main.py" "$v/usr/share/$APP_NAME/main.py" || die "paketteki main.py depodakiyle aynı değil"
cmp -s "$common/LICENSE" "$v/usr/share/licenses/$APP_NAME/LICENSE" || die "paketteki LICENSE common/LICENSE ile aynı değil"
ver_out=$("$v/usr/bin/$APP_NAME" --version) || die "--version başarısız"
[ "$ver_out" = "$APP_NAME $VERSION" ] || die "--version çıktısı beklenmedik: '$ver_out'"
log "--version: $ver_out"
if have desktop-file-validate; then
    desktop-file-validate "$v/usr/share/applications/$APP_ID.desktop" >&2 || die "desktop-file-validate başarısız"
    log "desktop-file-validate: geçti (paket içi kopya)"
fi
if have appstreamcli; then
    appstreamcli validate --no-net "$v/usr/share/metainfo/$APP_ID.metainfo.xml" >&2 || die "appstreamcli validate başarısız"
    log "appstreamcli validate --no-net: geçti (paket içi kopya)"
fi
if st=$("$v/usr/bin/$APP_NAME" --selftest 2>&1); then
    log "--selftest: $st"
else
    warn "--selftest başarısız (bilgi amaçlı; çalışma zamanı bağımlılıkları kurulu olmayabilir): $(printf '%s' "$st" | tr '\n' ' ')"
fi

if have namcap; then
    log "namcap (bulgular ölümcül değil)"
    namcap "$pkgbuild" >&2 || warn "namcap PKGBUILD bulgu bildirdi"
    namcap "$pkg" >&2 || warn "namcap paket bulgu bildirdi"
else
    log "namcap yok — atlandı"
fi

# ---------------------------------------------------------------- 5) .SRCINFO (asıl PKGBUILD'den)
(cd "$script_dir" && makepkg --printsrcinfo) > "$work/SRCINFO" || die "makepkg --printsrcinfo başarısız"
if cmp -s "$work/SRCINFO" "$script_dir/.SRCINFO" 2>/dev/null; then
    log ".SRCINFO güncel"
else
    cp -f -- "$work/SRCINFO" "$script_dir/.SRCINFO"
    log ".SRCINFO yeniden üretildi: $script_dir/.SRCINFO"
fi

printf '%s  %s\n' "$(sha256sum "$pkg" | cut -d' ' -f1)" "$pkgfile_name"
log "TAMAM: $pkg"
