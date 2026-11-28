#!/bin/sh
# epson-tool — ortak kurulum betiği (kurulum düzeninin TEK KAYNAĞI).
#
# Kullanım:
#   packaging/common/install.sh [--prefix=/usr] [--destdir=DIR]
#   PREFIX=/usr DESTDIR=DIR packaging/common/install.sh
# Komut satırı seçenekleri ortam değişkenlerinden önceliklidir.
#
# Kurulan dosyalar (P = DESTDIR + PREFIX):
#   P/bin/epson-tool                                   0755  (epson-tool.sh)
#   P/share/epson-tool/main.py                         0644
#   P/share/epson-tool/VERSION                         0644  (metadata.env -> VERSION)
#   P/share/applications/<APP_ID>.desktop              0644
#   P/share/icons/hicolor/scalable/apps/<APP_ID>.svg   0644
#   P/share/icons/hicolor/256x256/apps/<APP_ID>.png    0644
#   P/share/metainfo/<APP_ID>.metainfo.xml             0644
#
# Bilinçli olarak YAPILMAYANLAR:
#   - Lisans dosyası kurulmaz (her format kendi geleneğiyle packaging/common/LICENSE'tan kurar).
#   - Python bytecode (.pyc) derlenmez (paketleyiciler kendi geleneğini uygular).
#   - Simge önbelleği / desktop veritabanı güncellenmez (paket yöneticisi tetikleyicileri yapar).
# Betik idempotenttir: tekrar çalıştırmak aynı sonucu verir.

set -eu

prog=$(basename -- "$0")

die() {
    printf '%s: HATA: %s\n' "$prog" "$*" >&2
    exit 1
}

usage() {
    cat <<'EOF'
Kullanım: install.sh [--prefix=PREFIX] [--destdir=DESTDIR]

  --prefix=PREFIX    kurulum öneki, mutlak yol (varsayılan: $PREFIX ya da /usr)
  --destdir=DESTDIR  hazırlama (staging) kök dizini (varsayılan: $DESTDIR ya da boş)
  -h, --help         bu yardımı göster

Örnek:  install.sh --prefix=/usr --destdir="$PWD/pkgroot"
EOF
}

PREFIX=${PREFIX:-/usr}
DESTDIR=${DESTDIR:-}

while [ $# -gt 0 ]; do
    case $1 in
        --prefix=*)  PREFIX=${1#--prefix=} ;;
        --prefix)    [ $# -ge 2 ] || die "--prefix bir değer gerektirir"; PREFIX=$2; shift ;;
        --destdir=*) DESTDIR=${1#--destdir=} ;;
        --destdir)   [ $# -ge 2 ] || die "--destdir bir değer gerektirir"; DESTDIR=$2; shift ;;
        -h|--help)   usage; exit 0 ;;
        *)           usage >&2; die "bilinmeyen argüman: $1" ;;
    esac
    shift
done

case $PREFIX in
    /*) ;;
    *)  die "PREFIX mutlak bir yol olmalı (verilen: '$PREFIX')" ;;
esac
# Sondaki eğik çizgileri at (/usr/ -> /usr); kök (/) için boş bırak.
while :; do
    case $PREFIX in
        */) PREFIX=${PREFIX%/} ;;
        *)  break ;;
    esac
done
case $DESTDIR in
    ''|/*) ;;
    *)     DESTDIR=$(pwd -P)/$DESTDIR ;;
esac
DESTDIR=${DESTDIR%/}

script_dir=$(cd -- "$(dirname -- "$0")" && pwd -P) || die "betik dizini belirlenemedi"
src_root=$(cd -- "$script_dir/../.." && pwd -P) || die "kaynak kök dizini belirlenemedi"

[ -r "$script_dir/metadata.env" ] || die "metadata.env bulunamadı: $script_dir/metadata.env"
# shellcheck source=metadata.env
. "$script_dir/metadata.env"
[ -n "${APP_ID:-}" ]  || die "metadata.env içinde APP_ID tanımlı değil"
[ -n "${VERSION:-}" ] || die "metadata.env içinde VERSION tanımlı değil"

main_py=$src_root/main.py
launcher=$script_dir/epson-tool.sh
desktop=$script_dir/$APP_ID.desktop
icon_svg=$script_dir/$APP_ID.svg
icon_png=$script_dir/$APP_ID.png
metainfo=$script_dir/$APP_ID.metainfo.xml

for f in "$main_py" "$launcher" "$desktop" "$icon_svg" "$icon_png" "$metainfo"; do
    [ -f "$f" ] || die "kaynak dosya eksik: $f
  (main.py, bu betiğe göre ../../main.py konumunda olmalı: depo ve kaynak arşivi aynı yerleşimi kullanır)"
done

command -v install >/dev/null 2>&1 || die "'install' komutu bulunamadı (coreutils gerekli)"

root=$DESTDIR$PREFIX

put() { # put MOD KAYNAK HEDEF
    install -m "$1" -- "$2" "$3" || die "kurulamadı: $2 -> $3"
    printf '  %s %s\n' "$1" "$3"
}

printf '%s: %s %s kuruluyor -> %s\n' "$prog" "$APP_NAME" "$VERSION" "${root:-/}"

for d in \
    "$root/bin" \
    "$root/share/epson-tool" \
    "$root/share/applications" \
    "$root/share/icons/hicolor/scalable/apps" \
    "$root/share/icons/hicolor/256x256/apps" \
    "$root/share/metainfo"
do
    install -d -m 0755 -- "$d" || die "dizin oluşturulamadı: $d"
done

put 0755 "$launcher" "$root/bin/epson-tool"
put 0644 "$main_py"  "$root/share/epson-tool/main.py"

ver_tmp=$(mktemp "${TMPDIR:-/tmp}/epson-tool-version.XXXXXX") || die "geçici dosya oluşturulamadı"
trap 'rm -f "$ver_tmp"' EXIT
printf '%s\n' "$VERSION" > "$ver_tmp"
put 0644 "$ver_tmp" "$root/share/epson-tool/VERSION"

put 0644 "$desktop"  "$root/share/applications/$APP_ID.desktop"
put 0644 "$icon_svg" "$root/share/icons/hicolor/scalable/apps/$APP_ID.svg"
put 0644 "$icon_png" "$root/share/icons/hicolor/256x256/apps/$APP_ID.png"
put 0644 "$metainfo" "$root/share/metainfo/$APP_ID.metainfo.xml"

printf '%s: tamamlandı.\n' "$prog"
