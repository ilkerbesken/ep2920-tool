#!/usr/bin/env bash
# epson-tool — Fedora/openSUSE ikili RPM'i üretir:
#   packaging/dist/<APP_NAME>-<VERSION>-<RELEASE>.noarch.rpm      (dist etiketi YOK)
#
# Akış:
#   1) packaging/common/build-source.sh  -> kaynak arşivi (Source0 ile aynı ad)
#   2) packaging/rpm/check-spec.sh       -> spec'in statik doğrulaması + %install/%files emülasyonu
#                                          (rpmbuild olmayan makinede de çalışır)
#   3) rpmbuild yoksa: net mesaj + çıkış 77
#   4) CI/rpm veritabanı denetimi -> gerekiyorsa --nodeps
#   5) rpmbuild -bb --define "_topdir packaging/.build/rpm/topdir" --define 'dist %{nil}'
#      (SOURCE_DATE_EPOCH = metadata.env RELEASE_EPOCH; ~/rpmbuild KULLANILMAZ)
#   6) Doğrulama: rpm -qpi/-qpl/--requires, yük (payload) açılıp desktop-file-validate +
#      appstreamcli validate --no-net + launcher --version; rpmlint kuruluysa (ölümcül değil)
#
# Ortam: CI=true (etkileşimsiz; BuildRequires denetimi check-spec.sh ile yapılır)
# Çıkış kodları: 0 başarı, 1 hata, 77 gerekli araç yok (atlandı).

set -euo pipefail
export LC_ALL=C
umask 022

log()  { printf '[rpm] %s\n' "$*" >&2; }
warn() { printf '[rpm] UYARI: %s\n' "$*" >&2; }
die()  { printf '[rpm] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[rpm] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
repo_root=$(cd -- "$pkg_dir/.." && pwd -P)
common=$pkg_dir/common
dist=$pkg_dir/dist
work=$pkg_dir/.build/rpm
spec=$script_dir/epson-tool.spec

[ -r "$common/metadata.env" ] || die "metadata.env bulunamadı: $common/metadata.env"
# shellcheck source=../common/metadata.env
. "$common/metadata.env"
case ${RELEASE_EPOCH:-} in ''|*[!0-9]*) die "metadata.env içinde geçerli RELEASE_EPOCH yok" ;; esac

have tar || skip "tar bulunamadı (GNU tar gerekli)"
tar --version 2>/dev/null | head -n 1 | grep -q 'GNU tar' || skip "GNU tar gerekli (build-source.sh)"
have gzip || skip "gzip bulunamadı"

# Release (dist etiketi olmadan): "1%{?dist}" -> 1
release=$(sed -n 's/^Release:[[:space:]]*\([0-9][0-9]*\)%{?dist}[[:space:]]*$/\1/p' "$spec" | head -n 1)
[ -n "$release" ] || die "spec'te 'Release: N%{?dist}' satırı bulunamadı"
spec_version=$(sed -n 's/^Version:[[:space:]]*\([^[:space:]]*\).*/\1/p' "$spec" | head -n 1)
[ "$spec_version" = "$VERSION" ] \
    || die "spec Version=$spec_version, metadata.env VERSION=$VERSION — spec'i (Version, Release, %changelog) güncelleyin"
rpm_name=$APP_NAME-$VERSION-$release.noarch.rpm

# ---------------------------------------------------------------- 1) kaynak arşivi
sha_line=$("$common/build-source.sh") || die "build-source.sh başarısız oldu"
tarball=$dist/$APP_NAME-$VERSION.tar.gz
[ -f "$tarball" ] || die "kaynak arşivi bulunamadı: $tarball"
log "kaynak: $sha_line"

# ---------------------------------------------------------------- 2) statik doğrulama
"$script_dir/check-spec.sh" "$tarball" || die "check-spec.sh başarısız (spec statik doğrulaması)"

# ---------------------------------------------------------------- 3) araç denetimi
if ! have rpmbuild; then
    skip "rpmbuild bulunamadı — RPM üretilemedi (spec statik doğrulaması GEÇTİ).
       Fedora: dnf install rpm-build desktop-file-utils appstream
       openSUSE: zypper install rpm-build desktop-file-utils AppStream"
fi

# ---------------------------------------------------------------- 4) bağımlılık denetimi
# check-spec.sh BuildRequires'ı statik olarak doğruladı; CI'da RPM veritabanı
# Ubuntu apt kurulumlarını bilmediği için rpmbuild çözümlemesini atlıyoruz.
nodeps=0
case ${CI:-} in
    true|TRUE|1)
        nodeps=1
        log "CI ortamı: rpmbuild --nodeps ile çalıştırılacak"
        ;;
esac
if [ "$nodeps" -eq 0 ]; then
    if ! have rpm; then
        nodeps=1
        warn "rpm veritabanı sorgulanamıyor: rpmbuild --nodeps kullanılacak"
    else
        for provider in desktop-file-utils /usr/bin/appstreamcli; do
            if ! rpm -q --whatprovides "$provider" >/dev/null 2>&1; then
                nodeps=1
                warn "rpm veritabanında '$provider' sağlayıcısı yok: --nodeps kullanılacak"
                break
            fi
        done
    fi
fi

# ---------------------------------------------------------------- 5) rpmbuild
topdir=$work/topdir
rm -rf -- "$topdir"
mkdir -p -- "$topdir"/{BUILD,BUILDROOT,RPMS,SOURCES,SPECS,SRPMS}
cp -- "$tarball" "$topdir/SOURCES/"
cp -- "$spec" "$topdir/SPECS/"

rpmbuild_args=(
    -bb
    --define "_topdir $topdir"
    --define 'dist %{nil}'
    --define 'use_source_date_epoch_as_buildtime 1'
    --define 'clamp_mtime_to_source_epoch 1'
    --define '_buildhost reproducible'
)
if [ "$nodeps" -eq 1 ]; then
    rpmbuild_args+=(--nodeps)
fi
log "rpmbuild -bb${nodeps:+ --nodeps} (topdir: $topdir)"
SOURCE_DATE_EPOCH=$RELEASE_EPOCH rpmbuild "${rpmbuild_args[@]}" \
    "$topdir/SPECS/$(basename -- "$spec")" >&2 || die "rpmbuild başarısız oldu"

built=$topdir/RPMS/noarch/$rpm_name
if [ ! -f "$built" ]; then
    printf '%s\n' "$topdir"/RPMS/*/*.rpm >&2 || true
    die "beklenen RPM bulunamadı: $built"
fi
mkdir -p -- "$dist"
cp -f -- "$built" "$dist/$rpm_name.tmp.$$"
chmod 0644 "$dist/$rpm_name.tmp.$$"
mv -f -- "$dist/$rpm_name.tmp.$$" "$dist/$rpm_name"
rpmfile=$dist/$rpm_name
log "üretildi: $rpmfile"

# ---------------------------------------------------------------- 6) doğrulama
v=$work/verify
rm -rf -- "$v"; mkdir -p -- "$v/root"

if have rpm; then
    rpm -qpi "$rpmfile" >&2
    log "bağımlılıklar:"
    rpm -qp --requires "$rpmfile" >&2
    rpm -qp --recommends "$rpmfile" >&2 || true
    rpm -qp --suggests "$rpmfile" >&2 || true
    [ "$(rpm -qp --qf '%{NAME}-%{VERSION}-%{RELEASE}.%{ARCH}' "$rpmfile")" = "${rpm_name%.rpm}" ] \
        || die "RPM başlığındaki NEVRA dosya adıyla uyuşmuyor"
    entries=$(rpm -qp --qf '[%{FILEMODES:perms} %{FILENAMES}\n]' "$rpmfile")
    printf '%s\n' "$entries" >&2
    license_path=$(printf '%s\n' "$entries" | awk '$1 !~ /^d/ && $2 ~ /^\/usr\/share\/licenses\/.*\/LICENSE$/ { print $2; exit }')
    case $license_path in
        "/usr/share/licenses/$APP_NAME/LICENSE"|"/usr/share/licenses/$APP_NAME-$VERSION/LICENSE") ;;
        *) die "RPM lisans yolu beklenen biçimde değil: '$license_path'" ;;
    esac
    got_list=$(printf '%s\n' "$entries" | awk '$1 !~ /^d/ { print substr($1, 2) " " $2 }' | sort -k2)
    exp_list=$(printf '%s\n' \
        "rwxr-xr-x /usr/bin/$APP_NAME" \
        "rw-r--r-- /usr/share/$APP_NAME/VERSION" \
        "rw-r--r-- /usr/share/$APP_NAME/main.py" \
        "rw-r--r-- /usr/share/applications/$APP_ID.desktop" \
        "rw-r--r-- /usr/share/icons/hicolor/256x256/apps/$APP_ID.png" \
        "rw-r--r-- /usr/share/icons/hicolor/scalable/apps/$APP_ID.svg" \
        "rw-r--r-- $license_path" \
        "rw-r--r-- /usr/share/metainfo/$APP_ID.metainfo.xml" | sort -k2)
    if [ "$got_list" != "$exp_list" ]; then
        printf 'beklenen:\n%s\nbulunan:\n%s\n' "$exp_list" "$got_list" >&2
        die "RPM dosya listesi/modları beklenenle uyuşmuyor"
    fi
    printf '%s\n' "$entries" | awk '$1 ~ /^d/ { print $2 }' | grep -x "/usr/share/$APP_NAME" >/dev/null \
        || die "RPM /usr/share/$APP_NAME dizinine sahip değil (%dir)"
    log "rpm dosya listesi: beklenen 8 dosya + %dir /usr/share/$APP_NAME"
fi

# Yükü aç (rpm2cpio+cpio ya da bsdtar)
if have rpm2cpio && have cpio; then
    (cd "$v/root" && rpm2cpio "$rpmfile" | cpio -idm --quiet)
elif have bsdtar; then
    bsdtar -C "$v/root" -xf "$rpmfile"
else
    warn "rpm2cpio/cpio ya da bsdtar yok: yük doğrulaması atlandı"
fi
if [ -f "$v/root/usr/bin/$APP_NAME" ]; then
    cmp -s "$repo_root/main.py" "$v/root/usr/share/$APP_NAME/main.py" || die "paketteki main.py depodakiyle aynı değil"
    got=$("$v/root/usr/bin/$APP_NAME" --version) || die "--version başarısız"
    [ "$got" = "$APP_NAME $VERSION" ] || die "--version çıktısı beklenmedik: '$got'"
    log "--version: $got"
    if have desktop-file-validate; then
        desktop-file-validate "$v/root/usr/share/applications/$APP_ID.desktop" >&2 || die "desktop-file-validate başarısız"
        log "desktop-file-validate: geçti (paket içi kopya)"
    fi
    if have appstreamcli; then
        appstreamcli validate --no-net "$v/root/usr/share/metainfo/$APP_ID.metainfo.xml" >&2 || die "appstreamcli validate başarısız"
        log "appstreamcli validate --no-net: geçti (paket içi kopya)"
    fi
    if st=$("$v/root/usr/bin/$APP_NAME" --selftest 2>&1); then
        log "--selftest: $st"
    else
        warn "--selftest başarısız (bilgi amaçlı): $(printf '%s' "$st" | tr '\n' ' ')"
    fi
fi

if have rpmlint; then
    log "rpmlint (bulgular ölümcül değil)"
    rpmlint -r "$script_dir/epson-tool.rpmlintrc" "$spec" "$rpmfile" >&2 || warn "rpmlint bulgu bildirdi"
else
    log "rpmlint yok — atlandı"
fi

printf '%s  %s\n' "$(sha256sum "$rpmfile" | cut -d' ' -f1)" "$rpm_name"
log "TAMAM: $rpmfile"
