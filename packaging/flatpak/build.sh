#!/usr/bin/env bash
# epson-tool — tek dosyalık Flatpak bundle üretir:
#   packaging/dist/<APP_ID>.flatpak
#
# Akış:
#   1) metadata.env tek kaynak; manifest statik olarak doğrulanır (PyYAML varsa YAML,
#      yoksa metin/kuruluş denetimi; ağ veya GUI KULLANILMAZ).
#   2) packaging/common/build-source.sh arşivi varsa doğrulanır, yoksa üretilir.
#   3) flatpak/flatpak-builder ve Platform/SDK 24.08 yerel kuruluysa:
#      packaging/.build/flatpak/{build,repo,state} altında flatpak-builder çalışır.
#   4) flatpak build-bundle -> packaging/dist/<APP_ID>.flatpak; flatpak bundle-info ile doğrulama.
#
# Ortam değişkenleri:
#   FLATPAK_OFFLINE=0   ilk derlemede PyPI tekerleklerini indirmeye izin verir
#                       (varsayılan 1: --disable-download, yalnızca yerel source cache)
#   CI=true             etkileşimsiz (betik zaten soru sormaz)
#
# Çıkış kodları: 0 başarı, 1 hata, 77 gerekli araç/runtime yok (atlandı).

set -euo pipefail
export LC_ALL=C
umask 022

log()  { printf '[flatpak] %s\n' "$*" >&2; }
warn() { printf '[flatpak] UYARI: %s\n' "$*" >&2; }
die()  { printf '[flatpak] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[flatpak] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
repo_root=$(cd -- "$pkg_dir/.." && pwd -P)
common=$pkg_dir/common
dist=$pkg_dir/dist
work=$pkg_dir/.build/flatpak

[ -r "$common/metadata.env" ] || die "metadata.env bulunamadı: $common/metadata.env"
# shellcheck source=../common/metadata.env
. "$common/metadata.env"
case ${RELEASE_EPOCH:-} in ''|*[!0-9]*) die "metadata.env içinde geçerli RELEASE_EPOCH yok" ;; esac

manifest=$script_dir/$APP_ID.yml
bundle_name=$APP_ID.flatpak
tarball=$dist/$APP_NAME-$VERSION.tar.gz
runtime_branch=24.08
[ -f "$manifest" ] || die "manifest bulunamadı: $manifest"

# ---------------------------------------------------------------- 1) manifest doğrulama
have python3 || skip "python3 bulunamadı (manifest doğrulaması için gerekli)"
python3 - "$manifest" "$tarball" "$APP_ID" "$VERSION" "$runtime_branch" >&2 <<'PY'
import os
import re
import sys

manifest, tarball, app_id, version, branch = sys.argv[1:]
text = open(manifest, encoding="utf-8").read()
errors = []
yaml = None
try:
    import yaml
except ImportError:
    pass

if yaml is not None:
    try:
        data = yaml.safe_load(text)
    except Exception as exc:
        errors.append("YAML ayrıştırılamadı: %s" % exc)
    else:
        def need(ok, message):
            if not ok:
                errors.append(message)

        need(isinstance(data, dict), "manifest kökü eşleme (mapping) değil")
        if isinstance(data, dict):
            need(data.get("app-id") == app_id, "app-id '%s', beklenen '%s'" % (data.get("app-id"), app_id))
            need(data.get("runtime") == "org.freedesktop.Platform", "runtime freedesktop Platform değil")
            need(str(data.get("runtime-version")) == branch, "runtime-version '%s', beklenen '%s'" % (data.get("runtime-version"), branch))
            need(data.get("sdk") == "org.freedesktop.Sdk", "SDK freedesktop Sdk değil")
            need(data.get("command") == "epson-tool", "command 'epson-tool' değil")
            args = data.get("finish-args") or []
            for arg in ("--share=ipc", "--share=network", "--socket=cups",
                        "--socket=wayland", "--socket=fallback-x11",
                        "--system-talk-name=org.freedesktop.Avahi",
                        "--device=usb", "--filesystem=/run/cups:ro"):
                need(arg in args, "finish-args eksik: %s" % arg)
            need(any(str(a).startswith("--talk-name=") for a in args), "finish-args içinde --talk-name yok")
            need(any(str(a).startswith("--filesystem=xdg-") for a in args), "xdg dosya izni yok")

            mods = data.get("modules") or []
            names = [m.get("name") for m in mods if isinstance(m, dict)]
            for name in ("python3", "pyqt6", "pillow", "pycups", "epson-tool"):
                need(name in names, "modül eksik: %s" % name)
            app = next((m for m in mods if isinstance(m, dict) and m.get("name") == "epson-tool"), {})
            commands = app.get("build-commands") or []
            need(any("packaging/common/install.sh" in c for c in commands), "install.sh çağrısı yok")
            sources = app.get("sources") or []
            expected = os.path.basename(tarball)
            need(any(s.get("type") == "archive" and str(s.get("path", "")).endswith(expected) for s in sources),
                 "uygulama kaynağı %s değil" % expected)
else:
    checks = [
        (r"^app-id:\s*%s\s*$" % re.escape(app_id), "app-id satırı"),
        (r"^runtime:\s*org\.freedesktop\.Platform\s*$", "runtime"),
        (r"^runtime-version:\s*['\"]?%s['\"]?\s*$" % re.escape(branch), "runtime-version"),
        (r"^sdk:\s*org\.freedesktop\.Sdk\s*$", "sdk"),
        (r"^command:\s*epson-tool\s*$", "command"),
        (r"^\s*-\s*name:\s*python3\s*$", "python3 modülü"),
        (r"^\s*-\s*name:\s*pyqt6\s*$", "PyQt6 modülü"),
        (r"^\s*-\s*name:\s*pillow\s*$", "Pillow modülü"),
        (r"^\s*-\s*name:\s*epson-tool\s*$", "uygulama modülü"),
        (r"packaging/common/install\.sh", "install.sh çağrısı"),
        (r"path:\s*\.\./dist/%s" % re.escape(os.path.basename(tarball)), "yerel kaynak arşivi yolu"),
    ]
    for pattern, label in checks:
        if re.search(pattern, text, re.M) is None:
            errors.append("metin denetimi başarısız: %s" % label)
    for arg in ("--share=ipc", "--share=network", "--socket=cups", "--socket=wayland",
                "--socket=fallback-x11", "--system-talk-name=org.freedesktop.Avahi",
                "--device=usb", "--filesystem=/run/cups:ro", "--talk-name=", "--filesystem=xdg-"):
        if arg not in text:
            errors.append("finish-args eksik: %s" % arg)

if errors:
    for error in errors:
        print("manifest doğrulama HATASI: %s" % error)
    sys.exit(1)
print("manifest doğrulaması geçti (yaml: %s)" % ("var" if yaml is not None else "yok — metin denetimi"))
PY

# ---------------------------------------------------------------- 2) kaynak arşivi
have sha256sum || skip "sha256sum bulunamadı (coreutils)"
if [ -f "$tarball" ] && [ -f "$tarball.sha256" ]; then
    expected_sha=$(awk 'NR == 1 { print $1 }' "$tarball.sha256")
else
    have tar || skip "tar bulunamadı (GNU tar gerekli)"
    have gzip || skip "gzip bulunamadı"
    sha_line=$("$common/build-source.sh") || die "build-source.sh başarısız oldu"
    expected_sha=${sha_line%% *}
fi
[ -f "$tarball" ] || die "kaynak arşivi bulunamadı: $tarball"
actual_sha=$(sha256sum "$tarball" | cut -d' ' -f1)
[ "$expected_sha" = "$actual_sha" ] \
    || die "kaynak arşivi SHA uyuşmuyor: beklenen $expected_sha, bulunan $actual_sha"
log "kaynak: $(basename -- "$tarball") sha256=$actual_sha"

# ---------------------------------------------------------------- 3) araçlar ve runtime'lar
have flatpak || skip "flatpak bulunamadı"
have flatpak-builder \
    || skip "flatpak-builder bulunamadı — Flatpak üretilemedi (manifest doğrulaması GEÇTİ).
       Debian/Ubuntu: apt install flatpak-builder
       Fedora: dnf install flatpak-builder
       Arch: pacman -S flatpak-builder"

arch=$(flatpak --default-arch)
case $arch in
    x86_64|aarch64) ;;
    *) skip "manifest yalnızca x86_64 ve aarch64 tekerlekleri içerir (bu sistem: $arch)" ;;
esac

for ref in "org.freedesktop.Platform//$runtime_branch" "org.freedesktop.Sdk//$runtime_branch"; do
    flatpak info "$ref" >/dev/null 2>&1 \
        || skip "$ref kurulu değil — çevrimdışı derleme için CI'da önceden kurulmalı:
       flatpak install -y flathub $ref"
done

FLATPAK_OFFLINE=${FLATPAK_OFFLINE:-1}
case $FLATPAK_OFFLINE in
    0|1) ;;
    *) die "FLATPAK_OFFLINE yalnızca 0 veya 1 olabilir" ;;
esac
if [ "$FLATPAK_OFFLINE" = 0 ]; then
    warn "FLATPAK_OFFLINE=0: flatpak-builder eksik PyPI kaynaklarını indirebilir"
fi

# ---------------------------------------------------------------- 4) flatpak-builder
builddir=$work/build
repo=$work/repo
state=$work/state
mkdir -p -- "$work" "$repo" "$state"
rm -rf -- "$builddir"

builder_opts=(
    --force-clean
    --repo="$repo"
    --state-dir="$state"
    --override-source-date-epoch="$RELEASE_EPOCH"
    --subject="$APP_NAME $VERSION"
)
if [ "$FLATPAK_OFFLINE" = 1 ]; then
    builder_opts+=(--disable-download)
fi

log "flatpak-builder (arch=$arch, offline=$FLATPAK_OFFLINE)"
SOURCE_DATE_EPOCH=$RELEASE_EPOCH flatpak-builder "${builder_opts[@]}" "$builddir" "$manifest" >&2 \
    || die "flatpak-builder başarısız oldu (kaynak önbelleği eksikse FLATPAK_OFFLINE=0 deneyin)"

if have appstreamcli; then
    appstreamcli validate --no-net "$common/$APP_ID.metainfo.xml" >&2 \
        || die "appstreamcli validate --no-net başarısız oldu"
    log "appstreamcli validate --no-net: geçti (kaynak metainfo)"
else
    warn "appstreamcli yok (appstream) — metainfo doğrulaması atlandı"
fi

# ---------------------------------------------------------------- 5) bundle + doğrulama
mkdir -p -- "$dist"
out_tmp=$work/$bundle_name
rm -f -- "$out_tmp"
flatpak build-bundle "$repo" "$out_tmp" "$APP_ID" >&2 || die "flatpak build-bundle başarısız oldu"
chmod 0644 "$out_tmp"
mv -f -- "$out_tmp" "$dist/$bundle_name"
bundle=$dist/$bundle_name
log "üretildi: $bundle ($(stat -c %s "$bundle") bayt)"

info=$work/bundle-info.txt
if flatpak bundle-info "$bundle" > "$info" 2>&1; then
    grep -q "ID: $APP_ID" "$info" || die "bundle APP_ID beklenmedik:
$(cat "$info")"
    grep -q "org.freedesktop.Platform.*$runtime_branch" "$info" \
        || die "bundle runtime beklenmedik:
$(cat "$info")"
    log "bundle-info: ID/runtime doğrulandı"
else
    warn "flatpak bundle-info başarısız oldu; temel bundle kontrollerine geçiliyor"
    cat "$info" >&2
    [ -f "$bundle" ] || die "bundle dosyası bulunamadı: $bundle"
    bundle_size=$(stat -c %s "$bundle")
    [ "$bundle_size" -gt 0 ] || die "bundle dosyası boş: $bundle"
    magic=$(head -c 12 "$bundle" | od -An -tx1 | tr -d ' \n')
    case $magic in
        666c617470616b00010089e5) ;;
        *) warn "bundle başlığı tanınmadı (beklenen 'flatpak\\0' + 010089e5, bulunan: $magic)" ;;
    esac
    grep -aq "app/$APP_ID/" "$bundle" \
        || warn "bundle içinde '$APP_ID' referansı bulunamadı"
    log "bundle-info atlandı: dosya mevcut ($bundle_size bayt), başlık: $magic"
fi

printf '%s  %s\n' "$(sha256sum "$bundle" | cut -d' ' -f1)" "$bundle_name"
log "TAMAM: $bundle"
