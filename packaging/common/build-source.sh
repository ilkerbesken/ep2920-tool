#!/bin/sh
# Tekrarlanabilir kaynak arşivi üretir:
#   packaging/dist/<APP_NAME>-<VERSION>.tar.gz   (+ .sha256)
#
# Arşiv içeriği (kök dizin <APP_NAME>-<VERSION>/):
#   main.py
#   packaging/common/...      (yalnızca bu dizin; diğer packaging/* dizinleri, dist/ ve .build/ HARİÇ)
#
# Tekrarlanabilirlik: GNU tar --sort=name, sahip 0:0, sabit mtime (metadata.env: RELEASE_EPOCH),
# normalleştirilmiş izinler (dizin/betik 0755, diğerleri 0644), gzip -n.
#
# Çıktı: ilerleme mesajları stderr'e; stdout'a YALNIZCA "<sha256>  <dosya-adı>" satırı yazılır:
#   sha=$(packaging/common/build-source.sh | cut -d' ' -f1)
#
# Seçenekler:
#   --no-verify   arşivi açıp install.sh ile geçici DESTDIR'e kurulum doğrulamasını atla
#   -h, --help
# Çıkış kodları: 0 başarı, 1 hata, 77 gerekli araç yok (GNU tar / gzip).

set -eu

prog=$(basename -- "$0")
log() { printf '%s: %s\n' "$prog" "$*" >&2; }
die() { printf '%s: HATA: %s\n' "$prog" "$*" >&2; exit 1; }
skip() { printf '%s: ATLANDI: %s\n' "$prog" "$*" >&2; exit 77; }

verify=1
while [ $# -gt 0 ]; do
    case $1 in
        --no-verify) verify=0 ;;
        -h|--help)   sed -n '2,20p' "$0"; exit 0 ;;
        *)           die "bilinmeyen argüman: $1" ;;
    esac
    shift
done

export LC_ALL=C
umask 022

command -v gzip >/dev/null 2>&1 || skip "gzip bulunamadı"
command -v tar  >/dev/null 2>&1 || skip "tar bulunamadı"
tar --version 2>/dev/null | head -n 1 | grep -q 'GNU tar' || skip "GNU tar gerekli (--sort=name desteği)"
if command -v sha256sum >/dev/null 2>&1; then
    sha256() { sha256sum "$1" | cut -d' ' -f1; }
elif command -v shasum >/dev/null 2>&1; then
    sha256() { shasum -a 256 "$1" | cut -d' ' -f1; }
else
    skip "sha256sum/shasum bulunamadı"
fi

script_dir=$(cd -- "$(dirname -- "$0")" && pwd -P)
src_root=$(cd -- "$script_dir/../.." && pwd -P)
# shellcheck source=metadata.env
. "$script_dir/metadata.env"

[ -f "$src_root/main.py" ] || die "main.py bulunamadı: $src_root/main.py"
case ${RELEASE_EPOCH:-} in
    ''|*[!0-9]*) die "metadata.env içinde geçerli RELEASE_EPOCH yok" ;;
esac

name=$APP_NAME-$VERSION
dist=$src_root/packaging/dist
out=$dist/$name.tar.gz

work=$(mktemp -d "${TMPDIR:-/tmp}/$APP_NAME-src.XXXXXX") || die "geçici dizin oluşturulamadı"
tmp_out=
cleanup() {
    rm -rf -- "$work"
    [ -z "$tmp_out" ] || rm -f -- "$tmp_out"
}
trap cleanup EXIT
trap 'exit 1' INT TERM HUP

stage=$work/stage/$name
mkdir -p -- "$stage/packaging/common"

log "hazırlanıyor: $name"
cp -- "$src_root/main.py" "$stage/main.py"
# packaging/common içeriği; çalışma artıkları hariç
tar -C "$script_dir" \
    --exclude='./__pycache__' --exclude='*.pyc' --exclude='*~' --exclude='*.swp' \
    --exclude='*.tmp.*' --exclude='.build' --exclude='dist' \
    -cf - . | tar -C "$stage/packaging/common" -xf -

# İzinleri normalleştir
find "$stage" -type d -exec chmod 0755 {} +
find "$stage" -type f -exec chmod 0644 {} +
find "$stage" -type f -name '*.sh' -exec chmod 0755 {} +

mkdir -p -- "$dist"
tmp_out=$out.tmp.$$
tar -C "$work/stage" \
    --format=gnu \
    --sort=name \
    --owner=0 --group=0 --numeric-owner \
    --mtime="@$RELEASE_EPOCH" \
    -cf - "$name" | gzip -9 -n > "$tmp_out"
mv -f -- "$tmp_out" "$out"   # atomik: eşzamanlı çağrılar aynı içeriği üretir
tmp_out=

sum=$(sha256 "$out")
sum_tmp=$out.sha256.tmp.$$
printf '%s  %s\n' "$sum" "$(basename -- "$out")" > "$sum_tmp"
mv -f -- "$sum_tmp" "$out.sha256"
log "üretildi: $out"

if [ "$verify" -eq 1 ]; then
    log "doğrulanıyor: arşiv açılıp install.sh --prefix=/usr --destdir=<geçici> çalıştırılıyor"
    vdir=$work/verify
    mkdir -p -- "$vdir/src" "$vdir/root"
    tar -C "$vdir/src" -xzf "$out"
    top=$(cd "$vdir/src" && ls)
    [ "$top" = "$name" ] || die "arşiv kök dizini '$name' olmalı, bulunan: '$top'"

    "$vdir/src/$name/packaging/common/install.sh" --prefix=/usr --destdir="$vdir/root" >/dev/null \
        || die "arşivdeki install.sh başarısız oldu"

    expected="755 usr/bin/epson-tool
644 usr/share/applications/$APP_ID.desktop
644 usr/share/epson-tool/VERSION
644 usr/share/epson-tool/main.py
644 usr/share/icons/hicolor/256x256/apps/$APP_ID.png
644 usr/share/icons/hicolor/scalable/apps/$APP_ID.svg
644 usr/share/metainfo/$APP_ID.metainfo.xml"
    actual=$(cd "$vdir/root" && find . -type f -exec stat -c '%a %n' {} + | sed 's# \./# #' | sort -k2)
    if [ "$actual" != "$expected" ]; then
        printf '%s: beklenen kurulum düzeni:\n%s\n%s: bulunan:\n%s\n' "$prog" "$expected" "$prog" "$actual" >&2
        die "kurulum düzeni sözleşmeyle uyuşmuyor"
    fi
    printf '%s\n' "$actual" | sed 's/^/    /' >&2

    got=$("$vdir/root/usr/bin/epson-tool" --version) || die "kurulu launcher --version başarısız"
    [ "$got" = "$APP_NAME $VERSION" ] || die "--version çıktısı beklenmedik: '$got'"
    cmp -s "$src_root/main.py" "$vdir/root/usr/share/epson-tool/main.py" || die "kurulu main.py kaynakla aynı değil"
    log "doğrulama tamam (--version: $got)"
fi

printf '%s  %s\n' "$sum" "$(basename -- "$out")"
