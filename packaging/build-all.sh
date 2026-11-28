#!/usr/bin/env bash
# Tüm paket formatlarını sırayla üretir.
#
# Kullanım: packaging/build-all.sh [--only fmt[,fmt...]] [--skip-source] [--no-check]
#
#   --only LISTE    yalnızca listedeki formatlar (appimage,deb,rpm,aur,flatpak)
#   --skip-source   common/build-source.sh adımını atla (tarball zaten packaging/dist/ içindeyse)
#   --no-check      sondaki common/check-consistency.sh adımını atla
#
# Sıra: common/build-source.sh  ->  appimage deb rpm aur flatpak (her biri packaging/<fmt>/build.sh)
#       -> common/check-consistency.sh
# Durumlar: BAŞARILI (0) | ATLANDI (77: gerekli araç yok) | BAŞARISIZ (diğer) | yok (build.sh bulunmuyor)
# Çıkış kodu: herhangi bir adım BAŞARISIZ ise 1, aksi halde 0. Hatalı kullanımda 2.

set -u

all_formats=(appimage deb rpm aur flatpak)

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

usage() { sed -n '2,15p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

only=""
run_source=1
run_check=1
while [ $# -gt 0 ]; do
    case $1 in
        --only=*)      only=${1#--only=} ;;
        --only)        [ $# -ge 2 ] || { echo "build-all.sh: --only bir değer gerektirir" >&2; exit 2; }
                       only=$2; shift ;;
        --skip-source) run_source=0 ;;
        --no-check)    run_check=0 ;;
        -h|--help)     usage; exit 0 ;;
        *)             echo "build-all.sh: bilinmeyen argüman: $1" >&2; usage >&2; exit 2 ;;
    esac
    shift
done

formats=("${all_formats[@]}")
if [ -n "$only" ]; then
    formats=()
    IFS=',' read -r -a requested <<< "$only"
    for f in "${requested[@]}"; do
        f=${f// /}
        [ -n "$f" ] || continue
        ok=0
        for k in "${all_formats[@]}"; do [ "$f" = "$k" ] && ok=1; done
        if [ $ok -eq 0 ]; then
            echo "build-all.sh: bilinmeyen format: '$f' (geçerli: ${all_formats[*]})" >&2
            exit 2
        fi
        formats+=("$f")
    done
    [ ${#formats[@]} -gt 0 ] || { echo "build-all.sh: --only listesi boş" >&2; exit 2; }
fi

names=()
statuses=()
codes=()
durations=()

record() { names+=("$1"); statuses+=("$2"); codes+=("$3"); durations+=("$4"); }

run_step() { # run_step AD BETİK [ARG...]
    local name=$1 script=$2; shift 2
    if [ ! -f "$script" ]; then
        printf '\n=== %s: %s yok, atlanıyor ===\n' "$name" "${script#"$script_dir"/}"
        record "$name" "yok" "-" "-"
        return 0
    fi
    printf '\n=== %s: %s ===\n' "$name" "${script#"$script_dir"/}"
    local start rc end
    start=$(date +%s)
    if [ -x "$script" ]; then
        "$script" "$@"
    else
        bash "$script" "$@"
    fi
    rc=$?
    end=$(date +%s)
    local status
    case $rc in
        0)  status="BAŞARILI" ;;
        77) status="ATLANDI" ;;
        *)  status="BAŞARISIZ" ;;
    esac
    record "$name" "$status" "$rc" "$((end - start))s"
}

if [ $run_source -eq 1 ]; then
    # build-source.sh stdout'a yalnızca "<sha256>  <dosya>" yazar; günlükte görünmesi için aynen geçer.
    run_step "source" "$script_dir/common/build-source.sh"
fi

for fmt in "${formats[@]}"; do
    run_step "$fmt" "$script_dir/$fmt/build.sh"
done

if [ $run_check -eq 1 ]; then
    run_step "tutarlılık" "$script_dir/common/check-consistency.sh"
fi

# printf genişliği bayt sayar; Türkçe karakterler çok baytlı olduğundan karakter sayısına göre hizala
col() { local s=$1 w=$2 n; n=$((w - ${#s})); [ $n -lt 1 ] && n=1; printf '%s%*s' "$s" "$n" ""; }

failed=0
printf '\n'
col "ADIM" 13; col "DURUM" 11; col "KOD" 6; printf '%s\n' "SÜRE"
col "------------" 13; col "----------" 11; col "-----" 6; printf '%s\n' "------"
for i in "${!names[@]}"; do
    col "${names[$i]}" 13; col "${statuses[$i]}" 11; col "${codes[$i]}" 6; printf '%s\n' "${durations[$i]}"
    [ "${statuses[$i]}" = "BAŞARISIZ" ] && failed=1
done

if [ -d "$script_dir/dist" ]; then
    printf '\npackaging/dist/:\n'
    (cd "$script_dir/dist" && ls -1 2>/dev/null | sed 's/^/  /')
fi

exit $failed
