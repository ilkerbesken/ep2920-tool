#!/bin/sh
# <APP_ID>.svg -> <APP_ID>.png (256x256) yeniden üretir.
#
# Kullanım: packaging/common/render-icon.sh [--size=256] [--output=DOSYA]
#
# Sırayla denenen araçlar (ilk bulunan kullanılır; EPSON_TOOL_RENDERER ile zorlanabilir):
#   rsvg-convert  (librsvg)       — tercih edilen, PNG çıktısı zaman damgası içermez
#   magick        (ImageMagick 7) — tarih parçaları hariç tutulur
#   qtsvg         (python3 + PyQt6.QtSvg, QT_QPA_PLATFORM=offscreen)
# Hiçbiri yoksa 77 ile çıkar.

set -eu

prog=$(basename -- "$0")
die() { printf '%s: HATA: %s\n' "$prog" "$*" >&2; exit 1; }

script_dir=$(cd -- "$(dirname -- "$0")" && pwd -P)
# shellcheck source=metadata.env
. "$script_dir/metadata.env"

size=256
svg=$script_dir/$APP_ID.svg
out=$script_dir/$APP_ID.png

while [ $# -gt 0 ]; do
    case $1 in
        --size=*)   size=${1#--size=} ;;
        --output=*) out=${1#--output=} ;;
        -h|--help)  sed -n '2,10p' "$0"; exit 0 ;;
        *)          die "bilinmeyen argüman: $1" ;;
    esac
    shift
done

case $size in
    ''|*[!0-9]*) die "--size bir tamsayı olmalı" ;;
esac
[ -f "$svg" ] || die "SVG bulunamadı: $svg"

renderer=${EPSON_TOOL_RENDERER:-}
if [ -z "$renderer" ]; then
    if command -v rsvg-convert >/dev/null 2>&1; then
        renderer=rsvg-convert
    elif command -v magick >/dev/null 2>&1; then
        renderer=magick
    elif python3 -I -c 'import PyQt6.QtSvg' >/dev/null 2>&1; then
        renderer=qtsvg
    else
        printf '%s: rsvg-convert, magick ya da python3+PyQt6.QtSvg bulunamadı; ATLANDI\n' "$prog" >&2
        exit 77
    fi
fi

tmp=$out.tmp.$$
trap 'rm -f "$tmp"' EXIT

case $renderer in
    rsvg-convert)
        rsvg-convert --width="$size" --height="$size" --keep-aspect-ratio \
            --format=png --output="$tmp" "$svg"
        ;;
    magick)
        magick -background none -density 384 "$svg" -resize "${size}x${size}" \
            -strip -define png:exclude-chunks=date,time "PNG32:$tmp"
        ;;
    qtsvg)
        QT_QPA_PLATFORM=offscreen python3 -I -c '
import sys
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QGuiApplication, QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer
svg, out, size = sys.argv[1], sys.argv[2], int(sys.argv[3])
app = QGuiApplication(["render-icon"])
r = QSvgRenderer(svg)
if not r.isValid():
    sys.exit("geçersiz SVG: " + svg)
img = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
img.fill(Qt.GlobalColor.transparent)
p = QPainter(img)
p.setRenderHint(QPainter.RenderHint.Antialiasing)
p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
r.render(p)
p.end()
if not img.save(out, "PNG"):
    sys.exit("PNG yazılamadı: " + out)
' "$svg" "$tmp" "$size"
        ;;
    *)
        die "bilinmeyen EPSON_TOOL_RENDERER: $renderer (rsvg-convert|magick|qtsvg)"
        ;;
esac

[ -s "$tmp" ] || die "çıktı üretilemedi"
chmod 0644 "$tmp"
mv -f -- "$tmp" "$out"
trap - EXIT
printf '%s: %s -> %s (%sx%s, %s)\n' "$prog" "$(basename -- "$svg")" "$out" "$size" "$size" "$renderer" >&2
