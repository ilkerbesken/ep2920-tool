#!/usr/bin/env bash
# epson-tool — Debian/Ubuntu ikili paketi (.deb) üretir:
#   packaging/dist/<APP_NAME>_<VERSION>-<DEB_REVISION>_all.deb
#
# Akış:
#   1) packaging/common/build-source.sh  -> kaynak arşivi (stdout'ta yalnızca SHA satırı)
#   2) arşiv packaging/.build/deb/src/ altına açılır, içindeki install.sh
#      --prefix=/usr --destdir=packaging/.build/deb/pkgroot ile çalıştırılır
#   3) Debian dosyaları eklenir: /usr/share/doc/<pkg>/{copyright,changelog.Debian.gz},
#      lintian override; DEBIAN/{control,md5sums} üretilir
#   4) Paketleme: dpkg-deb varsa `dpkg-deb --root-owner-group -Zxz --build`;
#      yoksa ELLE: debian-binary + control.tar.xz + data.tar.xz -> ar arşivi
#      (sahip root:root, mtime = metadata.env RELEASE_EPOCH; tekrarlanabilir)
#   5) Doğrulama: ar üyeleri, tar içerikleri/sahipler/modlar, md5sums,
#      desktop-file-validate, appstreamcli validate --no-net, launcher --version
#      (+ dpkg-deb --info/--contents ve lintian, kuruluysa)
#
# Ortam değişkenleri:
#   DEB_REVISION    Debian revizyonu (varsayılan: 1)
#   DEB_FORCE_MANUAL=1   dpkg-deb olsa bile elle (ar + tar) üret
#   CI=true         etkileşimsiz (betik zaten soru sormaz)
#
# Çıkış kodları: 0 başarı, 1 hata, 77 gerekli araç yok (atlandı).

set -euo pipefail
export LC_ALL=C
umask 022

log()  { printf '[deb] %s\n' "$*" >&2; }
warn() { printf '[deb] UYARI: %s\n' "$*" >&2; }
die()  { printf '[deb] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[deb] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
repo_root=$(cd -- "$pkg_dir/.." && pwd -P)
common=$pkg_dir/common
dist=$pkg_dir/dist
work=$pkg_dir/.build/deb

[ -r "$common/metadata.env" ] || die "metadata.env bulunamadı: $common/metadata.env"
# shellcheck source=../common/metadata.env
. "$common/metadata.env"

DEB_REVISION=${DEB_REVISION:-1}
case $DEB_REVISION in ''|*[!0-9A-Za-z.+~]*) die "geçersiz DEB_REVISION: '$DEB_REVISION'" ;; esac
case ${RELEASE_EPOCH:-} in ''|*[!0-9]*) die "metadata.env içinde geçerli RELEASE_EPOCH yok" ;; esac

# ---------------------------------------------------------------- araçlar
have tar  || skip "tar bulunamadı (GNU tar gerekli)"
tar --version 2>/dev/null | head -n 1 | grep -q 'GNU tar' || skip "GNU tar gerekli (--sort/--owner=AD:ID)"
have xz      || skip "xz bulunamadı (Debian: xz-utils)"
have gzip    || skip "gzip bulunamadı"
have md5sum  || skip "md5sum bulunamadı (coreutils)"
have install || skip "install bulunamadı (coreutils)"
have stat    || skip "stat bulunamadı (coreutils)"

builder=manual
if have dpkg-deb && [ "${DEB_FORCE_MANUAL:-0}" != 1 ]; then
    builder=dpkg-deb
fi
# Doğrulama için ar üyelerini okuyabilen bir araç gerekir.
if have ar; then
    member() { ar p "$1" "$2"; }
    members() { ar t "$1"; }
elif have bsdtar; then
    member() { bsdtar -xOf "$1" "$2"; }
    members() { bsdtar -tf "$1"; }
else
    skip "ar (binutils) ya da bsdtar (libarchive-tools) bulunamadı: .deb doğrulanamaz"
fi

# ---------------------------------------------------------------- lisans eşlemesi
case $LICENSE_SPDX in
    GPL-3.0-or-later) dep5_license=GPL-3+ ; common_license=GPL-3 ;;
    *) die "LICENSE_SPDX='$LICENSE_SPDX' için DEP-5 eşlemesi yok; deb/build.sh içindeki copyright bölümünü güncelleyin" ;;
esac
grep -q 'GNU GENERAL PUBLIC LICENSE' "$common/LICENSE" && grep -q 'Version 3, 29 June 2007' "$common/LICENSE" \
    || die "common/LICENSE GPLv3 metni değil; copyright bölümünü güncelleyin"

pkgname=$APP_NAME
debver=$VERSION-$DEB_REVISION
deb_name=${pkgname}_${debver}_all.deb
maintainer="$MAINTAINER_NAME <$MAINTAINER_EMAIL>"

log "$pkgname $debver (araç: $builder)"

# ---------------------------------------------------------------- 1) kaynak arşivi
sha_line=$("$common/build-source.sh") || die "build-source.sh başarısız oldu"
sha=${sha_line%% *}
tarball=$dist/$APP_NAME-$VERSION.tar.gz
[ -f "$tarball" ] || die "kaynak arşivi bulunamadı: $tarball"
actual_sha=$(sha256sum "$tarball" | cut -d' ' -f1)
[ "$sha" = "$actual_sha" ] || die "build-source SHA ($sha) arşivle uyuşmuyor ($actual_sha)"
log "kaynak: $(basename -- "$tarball") sha256=$sha"

# ---------------------------------------------------------------- 2) hazırlama
rm -rf -- "$work"
mkdir -p -- "$work/src" "$work/pkgroot" "$work/verify"
tar -C "$work/src" -xzf "$tarball"
srcdir=$work/src/$APP_NAME-$VERSION
[ -f "$srcdir/packaging/common/install.sh" ] || die "arşivde packaging/common/install.sh yok"
root=$work/pkgroot

sh "$srcdir/packaging/common/install.sh" --prefix=/usr --destdir="$root" >&2 \
    || die "install.sh başarısız oldu"

# ---------------------------------------------------------------- 3) Debian dosyaları
docdir=$root/usr/share/doc/$pkgname
install -d -m 0755 "$docdir" "$root/usr/share/lintian/overrides"

release_year=${RELEASE_DATE%%-*}
cat > "$docdir/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: $APP_NAME
Upstream-Contact: $maintainer
Source: $HOMEPAGE

Files: *
Copyright: $release_year $MAINTAINER_NAME
License: $dep5_license

License: $dep5_license
 This program is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, either version 3 of the License, or
 (at your option) any later version.
 .
 This program is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.
 .
 You should have received a copy of the GNU General Public License
 along with this program.  If not, see <https://www.gnu.org/licenses/>.
 .
 On Debian systems, the complete text of the GNU General Public
 License version 3 can be found in "/usr/share/common-licenses/$common_license".
EOF

cl_date=$(date -u -R -d "@$RELEASE_EPOCH")
{
    printf '%s (%s) unstable; urgency=medium\n\n' "$pkgname" "$debver"
    printf '  * Upstream release %s (%s).\n' "$VERSION" "$RELEASE_DATE"
    printf '  * Binary package built from packaging/common (install.sh).\n\n'
    printf ' -- %s  %s\n' "$maintainer" "$cl_date"
} > "$work/changelog.Debian"
gzip -9 -n -c "$work/changelog.Debian" > "$docdir/changelog.Debian.gz"

# main.py "#!" satırı içerir ama launcher onu `python3 main.py` ile çalıştırır;
# sözleşme gereği 0644 kalır (main.py değiştirilmez).
cat > "$root/usr/share/lintian/overrides/$pkgname" <<EOF
# main.py is run by /usr/bin/$pkgname via "python3 main.py"; it is intentionally not executable.
$pkgname: script-not-executable [usr/share/$pkgname/main.py]
EOF

# İzinleri normalleştir (install.sh modları korunur: bin 0755, diğerleri 0644)
find "$root" -type d -exec chmod 0755 {} +
find "$root" -type f -exec chmod 0644 {} +
find "$root/usr/bin" -type f -exec chmod 0755 {} +

# ---------------------------------------------------------------- DEBIAN/
install -d -m 0755 "$root/DEBIAN"

(
    cd "$root"
    find . -path ./DEBIAN -prune -o -type f -print | sed 's#^\./##' | sort | while IFS= read -r f; do
        md5sum -- "$f"
    done
) > "$root/DEBIAN/md5sums"

# Installed-Size (KiB): dpkg-gencontrol ile aynı yöntem — dosya baytları + dizin/diğer nesne başına 1 KiB
inst_bytes=$(
    cd "$root"
    find . -path ./DEBIAN -prune -o -path . -o -printf '%y %s\n' |
        awk '$1 == "f" || $1 == "l" { s += $2; next } { s += 1024 } END { printf "%d", s }'
)
installed_size=$(( (inst_bytes + 1023) / 1024 ))

long_desc=$(printf '%s\n' "$DESCRIPTION" | fold -s -w 78 | sed -e 's/[[:space:]]*$//' -e 's/^/ /')

cat > "$root/DEBIAN/control" <<EOF
Package: $pkgname
Version: $debver
Architecture: all
Maintainer: $maintainer
Installed-Size: $installed_size
Depends: python3, python3-pyqt6, python3-pil, python3-cups, python3-sane
Recommends: sane-utils, snmp, avahi-utils, cups-client, cups-filters | libcupsfilters2-common, sane-airscan
Suggests: cups
Section: graphics
Priority: optional
Homepage: $HOMEPAGE
Description: $SUMMARY
$long_desc
EOF
chmod 0644 "$root/DEBIAN/control" "$root/DEBIAN/md5sums"

# control sözdizimi denetimi (dpkg-deb olmayan ortamlar için temel kurallar)
awk '
    BEGIN { ok = 1 }
    /^$/              { print "boş satır: " NR; ok = 0; next }
    /[ \t]$/          { print "satır sonunda boşluk: " NR; ok = 0 }
    /^[ \t]/          { if (!infield) { print "alan dışı devam satırı: " NR; ok = 0 }; next }
    /^[A-Za-z0-9][A-Za-z0-9-]*: ?/ {
        f = $0; sub(/:.*/, "", f)
        if (f in seen) { print "yinelenen alan: " f; ok = 0 }
        seen[f] = 1; infield = 1; next
    }
    { print "geçersiz satır " NR ": " $0; ok = 0 }
    END {
        n = split("Package Version Architecture Maintainer Description", req, " ")
        for (i = 1; i <= n; i++) if (!(req[i] in seen)) { print "eksik alan: " req[i]; ok = 0 }
        exit ok ? 0 : 1
    }' "$root/DEBIAN/control" >&2 || die "DEBIAN/control geçersiz"

# ---------------------------------------------------------------- 4) paketleme
mkdir -p -- "$dist"
out_tmp=$work/$deb_name

tar_opts=(--format=gnu --sort=name --owner=root:0 --group=root:0 --mtime="@$RELEASE_EPOCH")

if [ "$builder" = dpkg-deb ]; then
    SOURCE_DATE_EPOCH=$RELEASE_EPOCH dpkg-deb --root-owner-group -Zxz --build "$root" "$out_tmp" >&2 \
        || die "dpkg-deb --build başarısız oldu"
else
    log "dpkg-deb yok: .deb elle üretiliyor (ar + tar + xz)"
    printf '2.0\n' > "$work/debian-binary"
    tar -C "$root/DEBIAN" "${tar_opts[@]}" -cf - . | xz -6 --threads=1 -c > "$work/control.tar.xz"
    tar -C "$root" "${tar_opts[@]}" --exclude=./DEBIAN -cf - . | xz -6 --threads=1 -c > "$work/data.tar.xz"

    # ar üyesi: 60 baytlık başlık (dpkg-deb biçimi: ad sonunda '/' yok, uid/gid 0, mod 100644)
    ar_member() { # ar_member DOSYA AD
        local f=$1 name=$2 size
        size=$(stat -c %s -- "$f")
        [ ${#name} -le 16 ] || die "ar üye adı çok uzun: $name"
        printf '%-16s%-12s%-6s%-6s%-8s%-10s`\n' "$name" "$RELEASE_EPOCH" 0 0 100644 "$size"
        cat -- "$f"
        if (( size % 2 )); then printf '\n'; fi
    }
    {
        printf '!<arch>\n'
        ar_member "$work/debian-binary"  debian-binary
        ar_member "$work/control.tar.xz" control.tar.xz
        ar_member "$work/data.tar.xz"    data.tar.xz
    } > "$out_tmp"
fi
chmod 0644 "$out_tmp"
mv -f -- "$out_tmp" "$dist/$deb_name"
deb=$dist/$deb_name
log "üretildi: $deb ($(stat -c %s "$deb") bayt)"

# ---------------------------------------------------------------- 5) doğrulama
log "doğrulanıyor"
got_members=$(members "$deb" | tr '\n' ' ')
[ "$got_members" = "debian-binary control.tar.xz data.tar.xz " ] \
    || die "ar üyeleri beklenmedik: '$got_members'"
[ "$(member "$deb" debian-binary)" = "2.0" ] || die "debian-binary içeriği '2.0' değil"

v=$work/verify
mkdir -p -- "$v/control" "$v/data"
member "$deb" control.tar.xz | xz -dc > "$v/control.tar"
member "$deb" data.tar.xz    | xz -dc > "$v/data.tar"
tar -C "$v/control" -xf "$v/control.tar"
tar -C "$v/data"    -xf "$v/data.tar"

# Sahiplik: tüm girdiler uid/gid 0/0; ad alanı root/root (elle yol) ya da boş (0/0)
bad_owner=$(
    { tar -tvf "$v/control.tar"; tar -tvf "$v/data.tar"; } | awk '$2 != "root/root" && $2 != "0/0" { print }'
    { tar --numeric-owner -tvf "$v/control.tar"; tar --numeric-owner -tvf "$v/data.tar"; } | awk '$2 != "0/0" { print }'
)
[ -z "$bad_owner" ] || die "root:root olmayan girdiler:
$bad_owner"

ctl_list=$(tar -tf "$v/control.tar" | sort | tr '\n' ' ')
[ "$ctl_list" = "./ ./control ./md5sums " ] || die "control.tar içeriği beklenmedik: '$ctl_list'"
n_debian=$(tar -tf "$v/data.tar" | grep -c '^\./DEBIAN' || true)
[ "$n_debian" = 0 ] || die "data.tar içinde DEBIAN/ var"

expected="755 usr/bin/$pkgname
644 usr/share/applications/$APP_ID.desktop
644 usr/share/doc/$pkgname/changelog.Debian.gz
644 usr/share/doc/$pkgname/copyright
644 usr/share/$pkgname/VERSION
644 usr/share/$pkgname/main.py
644 usr/share/icons/hicolor/256x256/apps/$APP_ID.png
644 usr/share/icons/hicolor/scalable/apps/$APP_ID.svg
644 usr/share/lintian/overrides/$pkgname
644 usr/share/metainfo/$APP_ID.metainfo.xml"
actual=$(cd "$v/data" && find . -type f -exec stat -c '%a %n' {} + | sed 's# \./# #' | sort -k2)
if [ "$actual" != "$(printf '%s\n' "$expected" | sort -k2)" ]; then
    printf 'beklenen:\n%s\nbulunan:\n%s\n' "$expected" "$actual" >&2
    die "data.tar dosya listesi/modları beklenenle uyuşmuyor"
fi
bad_dirs=$(cd "$v/data" && find . -type d ! -perm 0755)
[ -z "$bad_dirs" ] || die "0755 olmayan dizinler: $bad_dirs"

(cd "$v/data" && md5sum --quiet -c "$v/control/md5sums") >&2 || die "md5sums doğrulaması başarısız"
cmp -s "$repo_root/main.py" "$v/data/usr/share/$pkgname/main.py" || die "paketteki main.py depodakiyle aynı değil"
grep -qx "Version: $debver" "$v/control/control" || die "control: Version alanı beklenmedik"
grep -qx 'Architecture: all' "$v/control/control" || die "control: Architecture: all değil"

got=$("$v/data/usr/bin/$pkgname" --version) || die "kurulu ağaçta --version başarısız"
[ "$got" = "$APP_NAME $VERSION" ] || die "--version çıktısı beklenmedik: '$got'"
log "--version: $got"

if have desktop-file-validate; then
    desktop-file-validate "$v/data/usr/share/applications/$APP_ID.desktop" >&2 || die "desktop-file-validate başarısız"
    log "desktop-file-validate: geçti (paket içi kopya)"
else
    warn "desktop-file-validate yok (desktop-file-utils) — atlandı"
fi
if have appstreamcli; then
    appstreamcli validate --no-net "$v/data/usr/share/metainfo/$APP_ID.metainfo.xml" >&2 || die "appstreamcli validate başarısız"
    log "appstreamcli validate --no-net: geçti (paket içi kopya)"
else
    warn "appstreamcli yok (appstream) — atlandı"
fi
if have python3; then
    if st=$("$v/data/usr/bin/$pkgname" --selftest 2>&1); then
        log "--selftest: $st"
    else
        warn "--selftest başarısız (bilgi amaçlı; bu makinede çalışma zamanı bağımlılıkları eksik olabilir): $(printf '%s' "$st" | tr '\n' ' ')"
    fi
fi

if have dpkg-deb; then
    dpkg-deb --info "$deb" >&2 || die "dpkg-deb --info başarısız"
    dpkg-deb --contents "$deb" >&2 || die "dpkg-deb --contents başarısız"
fi
if have lintian; then
    log "lintian çalıştırılıyor (bulgular ölümcül değil)"
    lintian --info "$deb" >&2 || warn "lintian bulgu bildirdi"
else
    log "lintian yok — atlandı"
fi

log "ar üyeleri:"
if have bsdtar; then bsdtar -tvf "$deb" >&2; else ar tv "$deb" >&2; fi
log "data.tar.xz içeriği:"
tar -tvf "$v/data.tar" >&2

printf '%s  %s\n' "$(sha256sum "$deb" | cut -d' ' -f1)" "$deb_name"
log "TAMAM: $deb"
