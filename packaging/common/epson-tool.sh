#!/bin/sh
# epson-tool launcher — PREFIX/bin/epson-tool olarak kurulur (install.sh).
#
# main.py'yi kendi gerçek konumuna göre bulur:
#   1) <bu betiğin dizini>/../share/epson-tool/main.py   (/usr, /usr/local, /app, AppDir/usr ...)
#   2) /usr/share/epson-tool/main.py                       (yedek)
#
# Ortam değişkenleri:
#   EPSON_TOOL_PYTHON   Python yorumlayıcısı (varsayılan: python3)
#
# Yalnızca İLK argüman olarak tanınan bayraklar:
#   --version    PREFIX/share/epson-tool/VERSION dosyasındaki sürümü yazar
#   --selftest   GUI açmadan zorunlu Python modüllerinin içe aktarılabildiğini denetler
#   --help       bu yardımı yazar
# Diğer tüm argümanlar main.py'ye (QApplication'a) aynen iletilir.

set -u

prog=epson-tool
PY=${EPSON_TOOL_PYTHON:-python3}

self=$(readlink -f -- "$0" 2>/dev/null) || self=$0
bindir=$(dirname -- "$self")

datadir=
for d in "$bindir/../share/epson-tool" /usr/share/epson-tool; do
    if [ -f "$d/main.py" ]; then
        datadir=$(cd -- "$d" && pwd -P) || datadir=$d
        break
    fi
done

die() {
    printf '%s: %s\n' "$prog" "$*" >&2
    exit 1
}

need_datadir() {
    [ -n "$datadir" ] || die "main.py bulunamadı (aranan: $bindir/../share/epson-tool/main.py, /usr/share/epson-tool/main.py)"
}

case ${1-} in
    --version)
        need_datadir
        [ -r "$datadir/VERSION" ] || die "sürüm dosyası okunamadı: $datadir/VERSION"
        ver=
        IFS= read -r ver < "$datadir/VERSION" || :
        [ -n "$ver" ] || die "sürüm dosyası boş: $datadir/VERSION"
        printf '%s %s\n' "$prog" "$ver"
        exit 0
        ;;
    --selftest)
        need_datadir
        command -v "$PY" >/dev/null 2>&1 || die "Python yorumlayıcısı bulunamadı: $PY (EPSON_TOOL_PYTHON ile değiştirilebilir)"
        # -I KULLANILMAZ: AppImage/Flatpak PYTHONPATH ile modül sağlayabilir.
        # PYTHONSAFEPATH=1 (Python >= 3.11) geçerli dizini sys.path'e eklemez;
        # eski sürümler bu değişkeni yok sayar.
        PYTHONSAFEPATH=1
        export PYTHONSAFEPATH
        exec "$PY" -c '
import importlib, sys
missing = []
for mod in ("PyQt6.QtWidgets", "PIL", "cups", "sane"):
    try:
        importlib.import_module(mod)
    except Exception as exc:
        missing.append("%s (%s: %s)" % (mod, type(exc).__name__, exc))
if missing:
    sys.stderr.write("epson-tool: eksik Python modülleri:\n")
    for m in missing:
        sys.stderr.write("  - %s\n" % m)
    print("FAIL")
    sys.exit(1)
print("OK")
'
        ;;
    --help|-h)
        printf 'Kullanım: %s [--version | --selftest | --help | Qt seçenekleri...]\n' "$prog"
        printf 'Ortam: EPSON_TOOL_PYTHON=<yorumlayıcı> (varsayılan: python3)\n'
        exit 0
        ;;
esac

need_datadir
exec "$PY" "$datadir/main.py" "$@"
