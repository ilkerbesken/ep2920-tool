#!/usr/bin/env bash
# epson-tool — tek dosyalık PyQt6 uygulamasından x86_64 AppImage üretir:
#   packaging/dist/<APP_NAME>-<VERSION>-x86_64.AppImage
#
# Akış:
#   1) packaging/common/metadata.env TEK KAYNAK olarak source edilir; sürüm/APP_ID oradan gelir.
#   2) packaging/common/build-source.sh -> kaynak arşivi (stdout'ta yalnızca SHA satırı), SHA doğrulanır.
#   3) Geçici iş packaging/.build/appimage/ altında; arşiv src/ içine açılır ve içindeki
#      install.sh --prefix=/usr --destdir=<AppDir> çağrılır (kurulum düzeni çoğaltılmaz).
#   4) AppDir tamamlanır: AppRun, kök .desktop/simge, LICENSE, gömülü Python 3 + stdlib,
#      PyQt6/PIL (helper.py prune-pyqt6), Qt eklentileri (helper.py copy-qt-plugins),
#      ELF bağımlılıkları (helper.py bundle-libs). cups/sane Python modülleri GÖMÜLMEZ;
#      host'tan PYTHONPATH ile alınır (bkz. README.md).
#   5) appimagetool, helper.py extract-runtime ile ayıklanmış/sıfırlanmış tip 2 runtime ile
#      AppDir'den AppImage yazar (imza/güncelleme bilgisi taşınmaz, -n ile AppStream atlanır).
#   6) Doğrulama: çıktı tekrar helper.py extract-runtime ile denetlenir, --appimage-extract
#      açılır; AppRun --version (GUI'siz), --selftest (bilgi amaçlı), bundled Python sys.prefix,
#      main.py eşleşmesi, isteğe bağlı desktop-file-validate/appstreamcli.
#
# Ortam değişkenleri:
#   APPIMAGETOOL              appimagetool yolu (varsayılan: PATH, ~/.local/bin, /usr/local/bin)
#   APPIMAGE_ARCH             hedef mimari (varsayılan: x86_64)
#   APPIMAGE_TOOL_URL         indirilecek appimagetool AppImage adresi (varsayılan: AppImageKit continuous)
#   APPIMAGE_NO_DOWNLOAD=1    araç yoksa indirme yapma, doğrudan 77 dön
#   APPIMAGE_KEEP_WORK=1      packaging/.build/appimage/ içeriğini silme (hata ayıklama)
#
# Çıkış kodları: 0 başarı, 1 hata, 77 gerekli araç yok (atlandı).
# Stdout'a yalnızca "<sha256>  <AppImage-adı>" yazılır; diğer her şey stderr'dedir.

set -euo pipefail
export LC_ALL=C
umask 022

log()  { printf '[appimage] %s\n' "$*" >&2; }
warn() { printf '[appimage] UYARI: %s\n' "$*" >&2; }
die()  { printf '[appimage] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[appimage] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }
shquote() { python3 -c 'import shlex,sys; print(shlex.quote(sys.argv[1]))' "$1"; }

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
repo_root=$(cd -- "$pkg_dir/.." && pwd -P)
common=$pkg_dir/common
dist=$pkg_dir/dist
work=$pkg_dir/.build/appimage
helper=$script_dir/helper.py
excludes=$script_dir/excludelist

[ -r "$common/metadata.env" ] || die "metadata.env bulunamadı: $common/metadata.env"
# shellcheck source=../common/metadata.env
. "$common/metadata.env"
[ -n "${APP_NAME:-}" ] && [ -n "${APP_ID:-}" ] && [ -n "${VERSION:-}" ] \
    || die "metadata.env içinde APP_NAME/APP_ID/VERSION tanımlı değil"
case ${RELEASE_EPOCH:-} in ''|*[!0-9]*) die "metadata.env içinde geçerli RELEASE_EPOCH yok" ;; esac

arch=${APPIMAGE_ARCH:-x86_64}
case $arch in x86_64|aarch64) ;; *) die "desteklenmeyen APPIMAGE_ARCH: '$arch'" ;; esac
appimage_name=$APP_NAME-$VERSION-$arch.AppImage

# ---------------------------------------------------------------- temel araçlar
have tar || skip "tar bulunamadı (GNU tar gerekli)"
tar --version 2>/dev/null | grep -q 'GNU tar' || skip "GNU tar gerekli (build-source.sh)"
have gzip    || skip "gzip bulunamadı"
have install || skip "install bulunamadı (coreutils)"
have find    || skip "find bulunamadı (findutils)"
have touch   || skip "touch bulunamadı (coreutils)"
have ldd     || skip "ldd bulunamadı (bundle-libs için)"
have python3 || skip "python3 bulunamadı"
[ -r "$helper" ] || die "helper.py bulunamadı: $helper"
[ -r "$excludes" ] || die "excludelist bulunamadı: $excludes"

if have sha256sum; then
    sha256_file() { sha256sum "$1" | cut -d' ' -f1; }
elif have shasum; then
    sha256_file() { shasum -a 256 "$1" | cut -d' ' -f1; }
else
    skip "sha256sum/shasum bulunamadı"
fi

rm -rf -- "$work"
mkdir -p -- "$work/tools" "$work/verify"
cleanup() {
    if [ "${APPIMAGE_KEEP_WORK:-0}" = 1 ]; then
        log "geçici dizin korundu: $work"
    else
        rm -rf -- "$work"
    fi
}
trap cleanup EXIT
trap 'exit 1' INT TERM HUP

# ---------------------------------------------------------------- appimagetool
find_appimagetool() {
    if [ -n "${APPIMAGETOOL:-}" ]; then
        [ -x "$APPIMAGETOOL" ] || die "APPIMAGETOOL çalıştırılamıyor: $APPIMAGETOOL"
        printf '%s\n' "$APPIMAGETOOL"
        return 0
    fi
    if have appimagetool; then
        command -v appimagetool
        return 0
    fi
    local candidate
    for candidate in "${HOME:-}/.local/bin/appimagetool" /usr/local/bin/appimagetool /usr/bin/appimagetool; do
        [ -n "$candidate" ] && [ -x "$candidate" ] || continue
        printf '%s\n' "$candidate"
        return 0
    done
    return 1
}

tool=$(find_appimagetool || true)
if [ -z "$tool" ]; then
    if [ "${APPIMAGE_NO_DOWNLOAD:-0}" = 1 ]; then
        skip "appimagetool yok (APPIMAGE_NO_DOWNLOAD=1)"
    fi
    if have curl; then
        downloader() { curl -fL --retry 3 -o "$1" "$2"; }
    elif have wget; then
        downloader() { wget -O "$1" "$2"; }
    else
        skip "appimagetool yok ve curl/wget bulunamadı (indirme yapılamıyor)"
    fi
    url=${APPIMAGE_TOOL_URL:-https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage}
    log "appimagetool indiriliyor: $url"
    downloader "$work/tools/appimagetool.AppImage" "$url" >&2 || die "appimagetool indirilemedi: $url"
    chmod 0755 "$work/tools/appimagetool.AppImage"
    (cd "$work/tools" && ./appimagetool.AppImage --appimage-extract >/dev/null 2>&1) \
        || die "indirilen appimagetool açılamadı (--appimage-extract)"
    tool=$work/tools/squashfs-root/AppRun
    [ -x "$tool" ] || die "indirilen appimagetool içinde AppRun yok"
fi
log "appimagetool: $tool ($("$tool" --version 2>&1 | grep -m 1 appimagetool || true))"

# ---------------------------------------------------------------- Python bilgisi
if ! QT_QPA_PLATFORM=offscreen python3 -c 'import PyQt6.QtWidgets, PIL' >/dev/null 2>&1; then
    skip "derleme ortamında PyQt6.QtWidgets ve/veya PIL yok (bkz. README.md CI ön koşulları)"
fi

py_lines=$(python3 - <<'PY'
import os, sys, sysconfig
paths = sysconfig.get_paths()
print(os.path.realpath(sys.executable))
print(paths["stdlib"])
print(paths["platstdlib"])
print(paths["purelib"])
print(paths["platlib"])
PY
)
mapfile -t py_info <<< "$py_lines"
[ "${#py_info[@]}" -eq 5 ] || die "Python yolları alınamadı"
py_exe=${py_info[0]}
py_stdlib=${py_info[1]}
py_platstdlib=${py_info[2]}
py_purelib=${py_info[3]}
py_platlib=${py_info[4]}
pyver=$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')

for d in "$py_exe" "$py_stdlib" "$py_platstdlib" "$py_purelib" "$py_platlib"; do
    [ -e "$d" ] || die "Python yolu bulunamadı: $d"
done

host_site=$(python3 - <<'PY'
import importlib.util
import os
import sysconfig

out = []
def add(path):
    if path and os.path.isdir(path) and path not in out:
        out.append(path)

for key in ("purelib", "platlib"):
    add(sysconfig.get_paths().get(key))
for mod in ("cups", "sane", "_sane"):
    try:
        spec = importlib.util.find_spec(mod)
    except Exception:
        spec = None
    if spec and spec.origin and not spec.origin.startswith("<"):
        add(os.path.dirname(spec.origin))
print(":".join(out))
PY
)
[ -n "$host_site" ] || warn "host Python site-packages dizini bulunamadı (cups/sane içe aktarımı başarısız olabilir)"

find_pkg() { # find_pkg AD -> kaynak dizin
    local name=$1 d
    d=$(python3 - "$name" <<'PY'
import importlib.util
import os
import sys

try:
    spec = importlib.util.find_spec(sys.argv[1])
except Exception:
    spec = None
if spec is not None:
    if spec.origin and not spec.origin.startswith("<"):
        print(os.path.dirname(spec.origin))
    elif spec.submodule_search_locations:
        print(next(iter(spec.submodule_search_locations)))
PY
    )
    if [ -n "$d" ] && [ -e "$d" ]; then printf '%s\n' "$d"; return 0; fi
    for d in "$py_purelib/$name" "$py_platlib/$name"; do
        if [ -e "$d" ]; then printf '%s\n' "$d"; return 0; fi
    done
    die "gerekli Python paketi bulunamadı: $name"
}
pyqt_src=$(find_pkg PyQt6)
pil_src=$(find_pkg PIL)

if [ -d "$pyqt_src/Qt6/plugins" ]; then
    qt_plugins=$pyqt_src/Qt6/plugins
elif [ -d "$py_platlib/PyQt6/Qt6/plugins" ]; then
    qt_plugins=$py_platlib/PyQt6/Qt6/plugins
else
    qt_plugins=$(QT_QPA_PLATFORM=offscreen python3 - <<'PY'
from PyQt6.QtCore import QLibraryInfo
enum = getattr(QLibraryInfo, "LibraryPath", QLibraryInfo)
print(QLibraryInfo.path(enum.PluginsPath))
PY
    )
fi
[ -d "$qt_plugins" ] || die "Qt eklenti dizini bulunamadı: $qt_plugins"
log "Python $pyver: $py_exe"
log "Qt eklentileri: $qt_plugins"

# ---------------------------------------------------------------- 1) kaynak arşivi
sha_line=$("$common/build-source.sh") || die "build-source.sh başarısız oldu"
sha=${sha_line%% *}
tarball=$dist/$APP_NAME-$VERSION.tar.gz
[ -f "$tarball" ] || die "kaynak arşivi bulunamadı: $tarball"
actual_sha=$(sha256_file "$tarball")
[ "$sha" = "$actual_sha" ] || die "build-source SHA ($sha) arşivle uyuşmuyor ($actual_sha)"
log "kaynak: $(basename -- "$tarball") sha256=$sha"

# ---------------------------------------------------------------- 2) AppDir iskeleti
mkdir -p -- "$work/src" "$work/appdir"
tar -C "$work/src" -xzf "$tarball"
srcdir=$work/src/$APP_NAME-$VERSION
[ -f "$srcdir/packaging/common/install.sh" ] || die "arşivde packaging/common/install.sh yok"
appdir=$work/appdir

sh "$srcdir/packaging/common/install.sh" --prefix=/usr --destdir="$appdir" >&2 \
    || die "install.sh başarısız oldu"

got=$("$appdir/usr/bin/$APP_NAME" --version) || die "AppDir içinde launcher --version başarısız"
[ "$got" = "$APP_NAME $VERSION" ] || die "--version çıktısı beklenmedik: '$got'"

# AppImage kökü: AppRun, .desktop ve simge (appimagetool sözleşmesi)
install -m 0644 "$srcdir/packaging/common/$APP_ID.desktop" "$appdir/$APP_ID.desktop"
install -m 0644 "$srcdir/packaging/common/$APP_ID.png" "$appdir/$APP_ID.png"
install -D -m 0644 "$srcdir/packaging/common/LICENSE" "$appdir/usr/share/licenses/$APP_NAME/LICENSE"

# ---------------------------------------------------------------- 3) gömülü Python
pyroot=$appdir/usr/lib/python$pyver
site_dest=$pyroot/site-packages
mkdir -p -- "$pyroot" "$site_dest"

tar -C "$py_stdlib" \
    --exclude='./site-packages' --exclude='./__pycache__' --exclude='./test' \
    --exclude='./idlelib' --exclude='./tkinter' --exclude='./ensurepip' \
    --exclude='./config-*' --exclude='./lib2to3' \
    --exclude='./lib-dynload/_tkinter*.so' \
    -cf - . | tar -C "$pyroot" -xf - || die "Python stdlib kopyalanamadı"

install -m 0755 -- "$py_exe" "$appdir/usr/bin/python3"
ln -sfn python3 "$appdir/usr/bin/python$pyver"

cp -a -- "$pyqt_src" "$site_dest/"
cp -a -- "$pil_src" "$site_dest/"
for extra in PIL.libs pillow.libs; do
    [ -d "$py_purelib/$extra" ] && cp -a -- "$py_purelib/$extra" "$site_dest/"
    [ -d "$py_platlib/$extra" ] && cp -a -- "$py_platlib/$extra" "$site_dest/"
done

python3 -I "$helper" prune-pyqt6 "$site_dest/PyQt6" -v >&2 || die "prune-pyqt6 başarısız"
python3 -I "$helper" copy-qt-plugins "$qt_plugins" "$appdir/usr/plugins" >&2 \
    || die "copy-qt-plugins başarısız"

# cups/sane GÖMÜLMEZ: host site-packages dizinleri çalışma anında PYTHONPATH'e eklenir.
envfile=$appdir/usr/share/epson-tool/appimage-env.sh
{
    printf 'EPSON_TOOL_LAUNCHER=%s\n' "$(shquote "$APP_NAME")"
    printf 'EPSON_TOOL_SITE_REL=%s\n' "$(shquote "usr/lib/python$pyver/site-packages")"
    printf 'EPSON_TOOL_PLUGINS_REL=%s\n' "$(shquote usr/plugins)"
    printf 'EPSON_TOOL_HOST_SITE=%s\n' "$(shquote "$host_site")"
} > "$envfile"

cat > "$appdir/AppRun" <<'APPRUN'
#!/bin/sh
# epson-tool AppImage giriş noktası (build.sh tarafından üretilir).
# Yalnızca ortamı kurar; GUI'yi common/epson-tool.sh launcher açar.
set -eu

self=$(readlink -f -- "$0" 2>/dev/null) || self=$0
APPDIR=$(CDPATH= cd -- "$(dirname -- "$self")" && pwd)
. "$APPDIR/usr/share/epson-tool/appimage-env.sh"

prefix=$APPDIR/usr
site=$APPDIR/$EPSON_TOOL_SITE_REL
plugins=$APPDIR/$EPSON_TOOL_PLUGINS_REL

export APPDIR
export PATH="$prefix/bin:$PATH"
export LD_LIBRARY_PATH="$prefix/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
export PYTHONHOME="$prefix"
export PYTHONNOUSERSITE=1
export PYTHONPATH="$site${EPSON_TOOL_HOST_SITE:+:$EPSON_TOOL_HOST_SITE}"
export QT_PLUGIN_PATH="$plugins${QT_PLUGIN_PATH:+:$QT_PLUGIN_PATH}"
export QT_QPA_PLATFORM_PLUGIN_PATH="$plugins/platforms"
export XDG_DATA_DIRS="$prefix/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
export EPSON_TOOL_PYTHON="$prefix/bin/python3"

exec "$prefix/bin/$EPSON_TOOL_LAUNCHER" "$@"
APPRUN
chmod 0755 "$appdir/AppRun"

# ---------------------------------------------------------------- 4) ELF bağımlılıkları
find "$appdir" -type d -exec chmod 0755 {} +
find "$appdir" -type f -exec chmod 0644 {} +
find "$appdir" -type f \( -name '*.so' -o -name '*.so.*' \) -exec chmod 0755 {} +
chmod 0755 "$appdir/AppRun" "$appdir/usr/bin/$APP_NAME" "$appdir/usr/bin/python3"

python3 -I "$helper" bundle-libs --appdir "$appdir" --exclude "$excludes" --strict >&2 \
    || die "bundle-libs başarısız (çözülemeyen bağımlılık)"

find "$appdir" -exec touch -h -d "@$RELEASE_EPOCH" {} + \
    || die "AppDir mtime'ları sabitlenemedi"

# ---------------------------------------------------------------- 5) AppImage
log "appimagetool çalıştırılıyor"
python3 -I "$helper" extract-runtime "$tool" "$work/runtime" >&2 || die "runtime ayıklanamadı"

mkdir -p -- "$dist"
out_tmp=$work/$appimage_name
SOURCE_DATE_EPOCH=$RELEASE_EPOCH TZ=UTC \
    "$tool" -n --runtime-file "$work/runtime" "$appdir" "$out_tmp" >&2 \
    || die "appimagetool başarısız oldu"
chmod 0755 "$out_tmp"
mv -f -- "$out_tmp" "$dist/$appimage_name"
appimage=$dist/$appimage_name
log "üretildi: $appimage ($(stat -c %s "$appimage") bayt)"

# ---------------------------------------------------------------- 6) doğrulama (GUI YOK)
log "doğrulanıyor"
python3 -I "$helper" extract-runtime "$appimage" "$work/verify-runtime" >&2 \
    || die "üretilen dosya tip 2 AppImage değil"

(cd "$work/verify" && "$appimage" --appimage-extract >/dev/null) \
    || die "--appimage-extract başarısız"
root=$work/verify/squashfs-root
for f in AppRun "$APP_ID.desktop" "$APP_ID.png" usr/bin/python3 usr/bin/$APP_NAME; do
    [ -e "$root/$f" ] || die "AppImage içinde $f yok"
done

cmp -s "$repo_root/main.py" "$root/usr/share/$APP_NAME/main.py" \
    || die "paketteki main.py depodakiyle aynı değil"

got=$("$root/AppRun" --version) || die "AppRun --version başarısız"
[ "$got" = "$APP_NAME $VERSION" ] || die "AppRun --version çıktısı beklenmedik: '$got'"
log "--version: $got"

prefix_check=$(PYTHONHOME="$root/usr" "$root/usr/bin/python3" -c 'import sys; print(sys.prefix)') \
    || die "gömülü Python çalıştırılamadı"
[ "$prefix_check" = "$root/usr" ] || die "gömülü Python sys.prefix beklenmedik: '$prefix_check'"

if st=$("$root/AppRun" --selftest 2>&1); then
    log "--selftest: $st"
else
    warn "--selftest başarısız (bilgi amaçlı; host'ta cups/sane eksik olabilir): $(printf '%s' "$st" | tr '\n' ' ')"
fi

if have desktop-file-validate; then
    desktop-file-validate "$root/$APP_ID.desktop" >&2 || die "desktop-file-validate başarısız"
    log "desktop-file-validate: geçti"
else
    warn "desktop-file-validate yok (desktop-file-utils) — atlandı"
fi
if have appstreamcli; then
    appstreamcli validate --no-net "$root/usr/share/metainfo/$APP_ID.metainfo.xml" >&2 \
        || die "appstreamcli validate başarısız"
    log "appstreamcli validate --no-net: geçti"
else
    warn "appstreamcli yok (appstream) — atlandı"
fi

sum=$(sha256_file "$appimage")
printf '%s  %s\n' "$sum" "$appimage_name"
log "TAMAM: $appimage"
