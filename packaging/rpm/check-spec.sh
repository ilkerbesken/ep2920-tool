#!/usr/bin/env bash
# epson-tool.spec için STATİK doğrulama + basit rpmbuild emülasyonu
# (rpmbuild/rpmspec/rpmlint bulunmayan ortamlar için; rpmbuild olan ortamda da zararsız).
#
# Kullanım: packaging/rpm/check-spec.sh [KAYNAK_ARŞİVİ]
#   KAYNAK_ARŞİVİ verilmezse packaging/dist/<APP_NAME>-<VERSION>.tar.gz kullanılır;
#   yoksa packaging/common/build-source.sh --no-verify ile üretilir.
#
# Denetimler:
#   1) Sözdizimi: %{...} / %(...) kapanışları (satır içinde), %if/%else/%endif dengesi,
#      bölümler (her biri tam bir kez), yorumlarda kaçırılmamış (%%'siz) makro yok.
#   2) Etiketler metadata.env ile aynı: Name, Version, License, URL, Summary, %description;
#      BuildArch: noarch; %global appid = APP_ID; Release: N%{?dist};
#      Source0 dosya adı = build-source arşiv adı (<APP_NAME>-<VERSION>.tar.gz).
#   3) Zorunlu Requires (common/DEPENDENCIES.md) mevcut; %changelog ilk girdisi geçerli
#      (gün adı tarihle uyumlu) ve <Version>-<Release> ile aynı.
#   4) Emülasyon: arşiv açılır (%autosetup -n), %install gövdesi makrolar genişletilerek
#      `sh -e` ile geçici BUILDROOT'a çalıştırılır, %check gövdesi çalıştırılır (araçlar varsa),
#      %files BUILDROOT ile karşılaştırılır: listelenip kurulmamış (rpmbuild: "File not found")
#      ve kurulup listelenmemiş ("Installed (but unpackaged) file(s) found") dosya olmamalı;
#      %license dosyası derleme dizininde olmalı. Ayrıca install.sh'in kanonik
#      `--prefix=/usr --destdir=` çağrısıyla aynı dosya listesi üretildiği doğrulanır.
# Bilinen makrolar dışında bir makro kalırsa hata verir (spec'e yeni makro eklenirse burada tanımlayın).
#
# Çıkış: 0 geçti, 1 hata, 77 gerekli araç yok.

set -euo pipefail
export LC_ALL=C
umask 022

log()  { printf '[rpm/check-spec] %s\n' "$*" >&2; }
warn() { printf '[rpm/check-spec] UYARI: %s\n' "$*" >&2; }
die()  { printf '[rpm/check-spec] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[rpm/check-spec] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
common=$pkg_dir/common
spec=$script_dir/epson-tool.spec
work=$pkg_dir/.build/rpm/check-spec

# shellcheck source=../common/metadata.env
. "$common/metadata.env"

have tar  || skip "tar bulunamadı"
have gzip || skip "gzip bulunamadı"
have date || skip "date bulunamadı"
[ -f "$spec" ] || die "spec bulunamadı: $spec"

errors=0
err() { printf '[rpm/check-spec]   HATA: %s\n' "$*" >&2; errors=$((errors + 1)); }
ok()  { printf '[rpm/check-spec]   ok: %s\n' "$*" >&2; }

# ---------------------------------------------------------------- 1) sözdizimi
log "1) sözdizimi: $spec"

syntax_out=$(awk '
    {
        line = $0; n = length(line); depth = 0; stack = ""
        for (i = 1; i <= n; i++) {
            c = substr(line, i, 1); nx = substr(line, i + 1, 1)
            if (c == "%" && nx == "%") { i++; continue }
            if (c == "%" && (nx == "{" || nx == "(")) { stack = stack nx; depth++; i++; continue }
            if (depth > 0) {
                if (c == "{" || c == "(") { stack = stack c; depth++; continue }
                if (c == "}" || c == ")") {
                    top = substr(stack, depth, 1)
                    if ((c == "}" && top != "{") || (c == ")" && top != "(")) {
                        printf "satır %d: eşleşmeyen \"%s\": %s\n", NR, c, line; depth = -1; break
                    }
                    stack = substr(stack, 1, depth - 1); depth--
                }
            }
        }
        if (depth > 0) printf "satır %d: kapanmamış makro (%s): %s\n", NR, stack, line
    }
    /^%if/    { lvl++ }
    /^%else/  { if (lvl < 1) printf "satır %d: %%if dışında %%else\n", NR }
    /^%endif/ { lvl--; if (lvl < 0) { printf "satır %d: fazladan %%endif\n", NR; lvl = 0 } }
    /^[ \t]*#/ {
        t = $0; gsub(/%%/, "", t)
        if (t ~ /%[{(A-Za-z_?!]/) printf "satır %d: yorumda kaçırılmamış makro (%%%% kullanın): %s\n", NR, $0
    }
    END { if (lvl != 0) printf "dosya sonu: %d adet kapanmamış %%if\n", lvl }
' "$spec")
if [ -n "$syntax_out" ]; then
    while IFS= read -r l; do err "$l"; done <<< "$syntax_out"
else
    ok "makro parantezleri, %if/%endif dengesi, yorumlar"
fi

# Bölümleri ayır
declare -A SEC=() CNT=()
cur=preamble
re_sec='^%(description|prep|build|install|check|files|changelog|package|pre|post|preun|postun|pretrans|posttrans|verifyscript|generate_buildrequires|conf)([[:space:]]|$)'
while IFS= read -r line || [ -n "$line" ]; do
    if [[ $line =~ $re_sec ]]; then
        cur=${BASH_REMATCH[1]}
        CNT[$cur]=$(( ${CNT[$cur]:-0} + 1 ))
        [ -n "${line#%"$cur"}" ] && err "bölüm başlığında argüman (alt paket desteklenmiyor): $line"
        continue
    fi
    SEC[$cur]+="$line"$'\n'
done < "$spec"

for s in description prep build install check files changelog; do
    c=${CNT[$s]:-0}
    if [ "$c" -ne 1 ]; then err "%$s bölümü $c kez bulundu (tam 1 olmalı)"; fi
done
for s in package pre post preun postun pretrans posttrans; do
    [ -z "${CNT[$s]:-}" ] || err "beklenmeyen bölüm: %$s"
done
[ "$errors" -eq 0 ] && ok "bölümler: description prep build install check files changelog"

# ---------------------------------------------------------------- makro genişletme
declare -A M=(
    [_prefix]=/usr
    [_bindir]=/usr/bin
    [_datadir]=/usr/share
    [_metainfodir]=/usr/share/metainfo
    [_licensedir]=/usr/share/licenses
    [dist]=
)
tag() { # tag ETİKET -> preamble'daki ilk değer
    printf '%s' "${SEC[preamble]}" | sed -n "s/^$1:[[:space:]]*//p" | head -n 1 | sed 's/[[:space:]]*$//'
}
while read -r _ gname gval; do
    [ -n "${gname:-}" ] && M[$gname]=$gval
done < <(printf '%s' "${SEC[preamble]}" | grep -E '^%global[[:space:]]+[A-Za-z_][A-Za-z0-9_]*[[:space:]]+' || true)

expand() { # expand METİN -> makrolar genişletilmiş metin
    local s=$1 prev k i
    for i in 1 2 3 4 5 6 7 8; do
        prev=$s
        for k in "${!M[@]}"; do
            s=${s//"%{$k}"/"${M[$k]}"}
            s=${s//"%{?$k}"/"${M[$k]}"}
        done
        [ "$s" = "$prev" ] && break
    done
    printf '%s' "$s"
}
re_left='%[{(A-Za-z_?!]'
leftover() { # leftover METİN -> genişletilmemiş makro varsa yazdırır
    local t=${1//%%/}
    if [[ $t =~ $re_left ]]; then printf '%s' "$t"; fi
}

spec_name=$(tag Name);       M[name]=$spec_name
spec_version=$(tag Version); M[version]=$spec_version
spec_release_raw=$(tag Release)
spec_url=$(tag URL);         M[url]=$spec_url
M[release]=$(expand "$spec_release_raw")

# ---------------------------------------------------------------- 2) etiketler
log "2) etiketler metadata.env ile"
chk() { # chk AD BULUNAN BEKLENEN
    if [ "$2" = "$3" ]; then ok "$1 = $2"; else err "$1 = '$2' (beklenen '$3')"; fi
}
chk Name      "$spec_name"        "$APP_NAME"
chk Version   "$spec_version"     "$VERSION"
chk License   "$(tag License)"    "$LICENSE_SPDX"
chk URL       "$spec_url"         "$HOMEPAGE"
chk Summary   "$(tag Summary)"    "$SUMMARY"
chk BuildArch "$(tag BuildArch)"  "noarch"
chk '%global appid' "${M[appid]:-}" "$APP_ID"
if [[ $spec_release_raw =~ ^[0-9]+%\{\?dist\}$ ]]; then
    ok "Release = $spec_release_raw (dist boşken: ${M[release]})"
else
    err "Release '$spec_release_raw' beklenen biçimde değil (N%{?dist})"
fi
src0=$(expand "$(tag Source0)")
[ -z "$(leftover "$src0")" ] || err "Source0 içinde bilinmeyen makro: $src0"
chk "Source0 dosya adı" "${src0##*/}" "$APP_NAME-$VERSION.tar.gz"
desc_spec=$(printf '%s' "${SEC[description]}" | tr '\n' ' ' | tr -s ' ' | sed 's/^ //; s/ $//')
chk "%description (boşluk normalize)" "$desc_spec" "$DESCRIPTION"

# ---------------------------------------------------------------- 3) bağımlılıklar ve changelog
log "3) bağımlılıklar ve %changelog"
requires=$(printf '%s' "${SEC[preamble]}" | sed -n 's/^Requires:[[:space:]]*//p' | sed 's/[[:space:]]*$//')
for r in python3 'python3dist(pyqt6)' 'python3dist(pillow)' 'python3dist(pycups)' python3-sane; do
    if grep -qxF -- "$r" <<< "$requires"; then ok "Requires: $r"; else err "zorunlu bağımlılık eksik: Requires: $r"; fi
done
printf '%s' "${SEC[preamble]}" | grep -E '^(Requires|Recommends|Suggests|BuildRequires):' | sed 's/^/[rpm\/check-spec]     /' >&2

first_cl=$(printf '%s' "${SEC[changelog]}" | grep -m 1 '^\*' || true)
re_cl='^\* (Mon|Tue|Wed|Thu|Fri|Sat|Sun) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) ([0-9]{1,2}) ([0-9]{4}) (.+ <[^>]+>) - ([^ ]+)$'
if [[ $first_cl =~ $re_cl ]]; then
    wd=${BASH_REMATCH[1]}; mon=${BASH_REMATCH[2]}; day=${BASH_REMATCH[3]}; year=${BASH_REMATCH[4]}
    evr=${BASH_REMATCH[6]}
    real_wd=$(date -u -d "$mon $day $year" +%a 2>/dev/null || echo '?')
    chk "%changelog gün adı ($mon $day $year)" "$wd" "$real_wd"
    chk "%changelog sürüm" "$evr" "$spec_version-${M[release]}"
    chk "%changelog bakımcı" "${BASH_REMATCH[5]}" "$MAINTAINER_NAME <$MAINTAINER_EMAIL>"
else
    err "%changelog ilk girdisi biçimsiz: '$first_cl'"
fi

# ---------------------------------------------------------------- 4) emülasyon
log "4) rpmbuild emülasyonu (%prep/%install/%check/%files)"
tarball=${1:-$pkg_dir/dist/$APP_NAME-$VERSION.tar.gz}
if [ ! -f "$tarball" ]; then
    log "kaynak arşivi yok, üretiliyor: build-source.sh --no-verify"
    "$common/build-source.sh" --no-verify >/dev/null || die "build-source.sh başarısız"
fi
[ -f "$tarball" ] || die "kaynak arşivi bulunamadı: $tarball"
[ "$(basename -- "$tarball")" = "${src0##*/}" ] || err "arşiv adı Source0 ile uyuşmuyor: $(basename -- "$tarball")"

rm -rf -- "$work"
mkdir -p -- "$work/BUILD" "$work/BUILDROOT" "$work/canonical"
buildroot=$work/BUILDROOT
M[buildroot]=$buildroot

prep=$(printf '%s' "${SEC[prep]}" | grep -E '^%(autosetup|setup)' | head -n 1 || true)
[ -n "$prep" ] || err "%prep içinde %autosetup/%setup yok"
setup_dir="$spec_name-$spec_version"
if [[ $prep =~ -n[[:space:]]+([^[:space:]]+) ]]; then setup_dir=$(expand "${BASH_REMATCH[1]}"); fi
tar -C "$work/BUILD" -xzf "$tarball"
builddir=$work/BUILD/$setup_dir
[ -d "$builddir" ] || die "%autosetup -n $setup_dir: arşivde bu kök dizin yok"
ok "%prep: $(basename -- "$tarball") -> BUILD/$setup_dir"

run_section() { # run_section AD
    local body
    body=$(expand "${SEC[$1]}")
    local lo; lo=$(leftover "$body")
    [ -z "$lo" ] || { err "%$1 içinde genişletilmemiş makro:"$'\n'"$lo"; return 1; }
    ( cd "$builddir" && RPM_BUILD_ROOT=$buildroot RPM_BUILD_DIR=$work/BUILD sh -e -c "$body" ) >&2
}
if run_section install; then ok "%install çalıştı"; else err "%install başarısız"; fi
if have desktop-file-validate && have appstreamcli; then
    if run_section check; then ok "%check çalıştı (desktop-file-validate, appstreamcli, --version)"; else err "%check başarısız"; fi
else
    warn "desktop-file-validate/appstreamcli yok: %check emülasyonu atlandı"
fi

# %files
declare -A COVERED=()
files_list=
while IFS= read -r fl; do
    fl=${fl%%#*}; fl=$(printf '%s' "$fl" | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')
    [ -n "$fl" ] || continue
    e=$(expand "$fl")
    directive=
    case $e in
        %license\ *|%doc\ *) directive=${e%% *}; e=${e#* } ;;
        %dir\ *)             directive=%dir;      e=${e#%dir } ;;
        %config*|%attr*|%ghost*|%verify*) err "%files: desteklenmeyen yönerge (check-spec.sh'i genişletin): $fl"; continue ;;
    esac
    lo=$(leftover "$e")
    [ -z "$lo" ] || { err "%files: genişletilmemiş makro: $fl"; continue; }
    case $directive in
        %license|%doc)
            if [ -f "$builddir/$e" ]; then ok "%files $directive $e (derleme dizininde var)"; else err "%files $directive: derleme dizininde yok: $e"; fi
            files_list+="$directive ${M[_licensedir]}/$spec_name/${e##*/}"$'\n'
            ;;
        %dir)
            if [ -d "$buildroot$e" ]; then ok "%files %dir $e"; else err "%files %dir: BUILDROOT'ta dizin yok: $e"; fi
            files_list+="%dir $e"$'\n'
            ;;
        *)
            case $e in /*) ;; *) err "%files: mutlak yol değil: $e"; continue ;; esac
            if [ -d "$buildroot$e" ] && [ ! -L "$buildroot$e" ]; then
                while IFS= read -r f; do COVERED[${f#"$buildroot"}]=1; done < <(find "$buildroot$e" \( -type f -o -type l \))
                files_list+="$e/ (özyinelemeli)"$'\n'
            elif [ -e "$buildroot$e" ] || [ -L "$buildroot$e" ]; then
                COVERED[$e]=1
                files_list+="$e"$'\n'
            else
                err "%files: File not found: $buildroot$e"
            fi
            ;;
    esac
done <<< "${SEC[files]}"

installed=$(cd "$buildroot" && find . \( -type f -o -type l \) | sed 's#^\.##' | sort)
unpackaged=
while IFS= read -r f; do
    [ -n "$f" ] || continue
    [ -n "${COVERED[$f]:-}" ] || unpackaged+="$f"$'\n'
done <<< "$installed"
if [ -n "$unpackaged" ]; then
    err "Installed (but unpackaged) file(s) found:"$'\n'"$unpackaged"
else
    ok "%files BUILDROOT'u tam kapsıyor ($(grep -c . <<< "$installed") dosya, eksik/fazla yok)"
fi

# install.sh kanonik çağrısıyla karşılaştır
sh "$builddir/packaging/common/install.sh" --prefix=/usr --destdir="$work/canonical" >/dev/null \
    || err "install.sh --prefix=/usr --destdir=... başarısız"
canon=$(cd "$work/canonical" && find . \( -type f -o -type l \) -exec stat -c '%a %n' {} + | sed 's# \./# /#' | sort -k2)
emul=$(cd "$buildroot" && find . \( -type f -o -type l \) -exec stat -c '%a %n' {} + | sed 's# \./# /#' | sort -k2)
if [ "$canon" = "$emul" ]; then
    ok "%install çıktısı = install.sh --prefix=/usr --destdir= çıktısı (yol + mod)"
else
    err "%install çıktısı kanonik install.sh çıktısından farklı:"$'\n'"spec:"$'\n'"$emul"$'\n'"kanonik:"$'\n'"$canon"
fi

log "genişletilmiş %files:"
printf '%s' "$files_list" | sed 's/^/[rpm\/check-spec]     /' >&2
log "BUILDROOT (mod yol):"
printf '%s\n' "$emul" | sed 's/^/[rpm\/check-spec]     /' >&2

if [ "$errors" -ne 0 ]; then
    die "$errors hata bulundu"
fi
log "GEÇTİ: $spec"
