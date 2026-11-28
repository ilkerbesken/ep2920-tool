#!/bin/sh
# Sürüm ve APP_ID tutarlılık denetimi (metadata.env = tek kaynak).
#
# Kullanım: packaging/common/check-consistency.sh [-q|--quiet]
#
# Denetlenenler:
#   1) packaging/common: ortak dosyaların adları/içerikleri (Icon=, <id>, ilk <release version>,
#      <release date>, <project_license>, launchable) metadata.env ile uyumlu mu.
#   2) packaging/<fmt>/ (appimage deb rpm aur flatpak): BULUNAN dizinlerdeki tüm metin dosyaları
#      ve dosya adları taranır; bulunmayan dizinler sessizce atlanır.
#      - APP_ID: '<...>.Ep2920Tool' biçimindeki her kimlik (büyük/küçük harf duyarsız aranır)
#        metadata.env'deki APP_ID ile BİREBİR aynı olmalı.
#      - Sürüm: aşağıdaki kalıplarda bulunan her sürüm metadata.env VERSION ile aynı olmalı
#        (deb revizyonu "-1" ve epoch "N:" karşılaştırmadan önce atılır):
#          epson-tool-X.Y.Z / epson-tool_X.Y.Z    (arşiv ve artefakt adları)
#          pkgver=X / pkgver = X                  (PKGBUILD, .SRCINFO)
#          Version: X                             (rpm .spec, deb control)
#          VERSION= / APP_VERSION= / PKG_VERSION= (betiklerde sabit atama)
#          X-AppImage-Version=X
#          <release ... version="X">              (dosyadaki İLK release)
#          debian/changelog                       (yalnızca ilk satır)
#          .spec %changelog                       (yalnızca ilk girdi)
#   3) main.py içindeki "vX.Y.Z" etiketi farklıysa yalnızca UYARI verir (main.py'ye dokunulmaz).
#
# Çıkış kodu: 0 uyumlu, 1 en az bir uyuşmazlık.

set -u
export LC_ALL=C

quiet=0
case ${1-} in
    -q|--quiet) quiet=1 ;;
    -h|--help)  sed -n '2,27p' "$0"; exit 0 ;;
    '') ;;
    *) printf 'check-consistency.sh: bilinmeyen argüman: %s\n' "$1" >&2; exit 2 ;;
esac

script_dir=$(cd -- "$(dirname -- "$0")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
src_root=$(cd -- "$pkg_dir/.." && pwd -P)
# shellcheck source=metadata.env
. "$script_dir/metadata.env"

fail=0
nmis=0   # toplam uyuşmazlık sayısı (bölüm başına OK kararı için)
say()      { [ "$quiet" -eq 1 ] || printf '%s\n' "$*"; }
mismatch() { printf '  UYUŞMAZ  %s\n' "$*"; fail=1; nmis=$((nmis + 1)); }
warn()     { printf '  UYARI    %s\n' "$*"; }

# ---------------------------------------------------------------- 1) common
say "[common]"
c_nmis_before=$nmis
for ext in desktop metainfo.xml svg png; do
    [ -f "$script_dir/$APP_ID.$ext" ] || mismatch "common/$APP_ID.$ext bulunamadı (dosya adı APP_ID ile eşleşmeli)"
done
desktop=$script_dir/$APP_ID.desktop
metainfo=$script_dir/$APP_ID.metainfo.xml
if [ -f "$desktop" ]; then
    v=$(sed -n 's/^Icon=//p' "$desktop" | head -n 1)
    [ "$v" = "$APP_ID" ] || mismatch "common/$APP_ID.desktop: Icon=$v (beklenen $APP_ID)"
    v=$(sed -n 's/^Exec=\([^ ]*\).*/\1/p' "$desktop" | head -n 1)
    [ "$v" = "$APP_NAME" ] || mismatch "common/$APP_ID.desktop: Exec=$v (beklenen $APP_NAME)"
fi
if [ -f "$metainfo" ]; then
    v=$(sed -n 's:.*<id>\([^<]*\)</id>.*:\1:p' "$metainfo" | head -n 1)
    [ "$v" = "$APP_ID" ] || mismatch "common/$APP_ID.metainfo.xml: <id>$v</id> (beklenen $APP_ID)"
    v=$(sed -n 's:.*<launchable type="desktop-id">\([^<]*\)</launchable>.*:\1:p' "$metainfo" | head -n 1)
    [ "$v" = "$APP_ID.desktop" ] || mismatch "common/$APP_ID.metainfo.xml: launchable=$v (beklenen $APP_ID.desktop)"
    v=$(sed -n 's:.*<project_license>\([^<]*\)</project_license>.*:\1:p' "$metainfo" | head -n 1)
    [ "$v" = "$LICENSE_SPDX" ] || mismatch "common/$APP_ID.metainfo.xml: project_license=$v (beklenen $LICENSE_SPDX)"
    rel=$(grep -m 1 '<release ' "$metainfo")
    v=$(printf '%s\n' "$rel" | sed -n 's/.*version="\([^"]*\)".*/\1/p')
    [ "$v" = "$VERSION" ] || mismatch "common/$APP_ID.metainfo.xml: ilk release version=$v (beklenen $VERSION)"
    v=$(printf '%s\n' "$rel" | sed -n 's/.*date="\([^"]*\)".*/\1/p')
    [ "$v" = "$RELEASE_DATE" ] || mismatch "common/$APP_ID.metainfo.xml: ilk release date=$v (beklenen $RELEASE_DATE)"
fi
[ "$nmis" -ne "$c_nmis_before" ] || say "  OK"

if [ -f "$src_root/main.py" ]; then
    v=$(grep -o '"v[0-9][0-9.]*"' "$src_root/main.py" | head -n 1 | tr -d '"v')
    if [ -n "$v" ] && [ "$v" != "$VERSION" ]; then
        warn "main.py arayüz etiketi v$v, metadata.env VERSION=$VERSION (main.py elle güncellenmeli)"
    fi
fi

# ---------------------------------------------------------------- 2) formatlar
# awk çıktısı: <satır>\t<tür>\t<değer>
scan_awk='
function emit(kind, val) { printf "%d\t%s\t%s\n", FNR, kind, val }
function norm(v) { sub(/^[0-9]+:/, "", v); if (v ~ /-/) sub(/-[^-]*$/, "", v); return v }
BEGIN { is_cl = (FNAME ~ /(^|\/)changelog$/); is_spec = (FNAME ~ /\.spec(\.in)?$/); in_cl = 0; rel_seen = 0 }
{
    line = $0

    # APP_ID adayları (her satırda, changelog dahil)
    s = line
    while (match(tolower(s), /[a-z0-9_-]+(\.[a-z0-9_-]+)*\.ep2920tool/)) {
        emit("APP_ID", substr(s, RSTART, RLENGTH))
        s = substr(s, RSTART + RLENGTH)
    }

    if (is_cl) {
        if (FNR == 1 && match(line, /^epson-tool \([^)]*\)/)) {
            v = substr(line, RSTART, RLENGTH); sub(/^epson-tool \(/, "", v); sub(/\)$/, "", v)
            emit("changelog", norm(v))
        }
        next
    }
    if (is_spec && line ~ /^%changelog/) { in_cl = 1; next }
    if (in_cl) {
        if (in_cl == 1 && line ~ /^\*/) {
            in_cl = 2
            if (match(line, /- *[0-9][^ \t]*[ \t]*$/)) {
                v = substr(line, RSTART, RLENGTH); sub(/^- */, "", v); sub(/[ \t]+$/, "", v)
                emit("%changelog", norm(v))
            }
        }
        next
    }

    s = line
    while (match(s, /epson-tool[-_][0-9]+(\.[0-9]+)+/)) {
        v = substr(s, RSTART, RLENGTH); sub(/^epson-tool[-_]/, "", v)
        emit("artefakt/arşiv adı", v)
        s = substr(s, RSTART + RLENGTH)
    }
    if (match(line, /^[ \t]*pkgver[ \t]*=[ \t]*["\047]?[0-9][^"\047 \t]*/)) {
        v = substr(line, RSTART, RLENGTH); sub(/^[ \t]*pkgver[ \t]*=[ \t]*["\047]?/, "", v)
        emit("pkgver", v)
    }
    if (match(line, /^[ \t]*Version:[ \t]*[0-9][^ \t]*/)) {
        v = substr(line, RSTART, RLENGTH); sub(/^[ \t]*Version:[ \t]*/, "", v)
        emit("Version:", norm(v))
    }
    if (match(line, /^[ \t]*(export[ \t]+)?(APP_|PKG_)?VERSION=["\047]?[0-9][^"\047 \t;]*/)) {
        v = substr(line, RSTART, RLENGTH); sub(/^.*VERSION=["\047]?/, "", v)
        emit("VERSION=", v)
    }
    if (match(line, /X-AppImage-Version=[^ \t]+/)) {
        v = substr(line, RSTART, RLENGTH); sub(/^X-AppImage-Version=/, "", v)
        emit("X-AppImage-Version", v)
    }
    if (!rel_seen && match(line, /<release[^>]*version="[^"]*"/)) {
        rel_seen = 1
        v = substr(line, RSTART, RLENGTH); sub(/^.*version="/, "", v); sub(/"$/, "", v)
        emit("<release>", v)
    }
}'

check_value() { # check_value RELYOL SATIR(0=dosya adı) TÜR DEĞER
    if [ "$2" = 0 ]; then loc="$1 (dosya adı)"; else loc="$1:$2"; fi
    case $3 in
        APP_ID)
            [ "$4" = "$APP_ID" ] || mismatch "$loc: APP_ID '$4' (beklenen '$APP_ID')"
            ;;
        *)
            [ "$4" = "$VERSION" ] || mismatch "$loc: $3 '$4' (beklenen '$VERSION')"
            ;;
    esac
}

tab=$(printf '\t')
for fmt in appimage deb rpm aur flatpak; do
    dir=$pkg_dir/$fmt
    [ -d "$dir" ] || continue
    say "[$fmt]"
    f_nmis_before=$nmis
    nfiles=0
    list=$(find "$dir" \( -name .git -o -name .build -o -name dist -o -name __pycache__ \) -prune -o -type f -print | sort)
    while IFS= read -r f; do
        [ -n "$f" ] || continue
        rel=${f#"$pkg_dir"/}
        # 1) dosya yolunun kendisi (ör. flatpak/<APP_ID>.yml, epson-tool-X.Y.Z.* adları)
        hits=$(printf '%s\n' "$rel" | awk -v FNAME="" "$scan_awk")
        while IFS="$tab" read -r _ kind val; do
            [ -n "$kind" ] || continue
            check_value "$rel" 0 "$kind" "$val"
        done <<HITS
$hits
HITS
        # 2) içerik — ikili ve boş dosyalar atlanır
        grep -Iq '' "$f" 2>/dev/null || continue
        nfiles=$((nfiles + 1))
        hits=$(awk -v FNAME="$f" "$scan_awk" "$f")
        while IFS="$tab" read -r ln kind val; do
            [ -n "$kind" ] || continue
            check_value "$rel" "$ln" "$kind" "$val"
        done <<HITS
$hits
HITS
    done <<EOF
$list
EOF
    [ "$nmis" -ne "$f_nmis_before" ] || say "  OK ($nfiles metin dosyası tarandı)"
done

if [ "$fail" -ne 0 ]; then
    printf 'SONUÇ: UYUŞMAZLIK VAR (APP_ID=%s, VERSION=%s)\n' "$APP_ID" "$VERSION"
    exit 1
fi
say "SONUÇ: tutarlı (APP_ID=$APP_ID, VERSION=$VERSION)"
exit 0
