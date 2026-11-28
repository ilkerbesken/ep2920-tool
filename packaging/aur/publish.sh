#!/usr/bin/env bash
# packaging/aur/PKGBUILD + .SRCINFO'yu AUR'a iter:  ssh://aur@aur.archlinux.org/<APP_NAME>.git
#
# YALNIZCA AUR_SSH_PRIVATE_KEY verilirse çalışır; yoksa net bir mesajla 77 (atlandı) döner.
#
# Kullanım:
#   AUR_SSH_PRIVATE_KEY=~/.ssh/aur packaging/aur/publish.sh [--dry-run]
#   --dry-run   her şeyi hazırlar ve commit'i gösterir, ama push ETMEZ
#
# Ortam değişkenleri:
#   AUR_SSH_PRIVATE_KEY  (zorunlu) AUR hesabına kayıtlı özel anahtar: dosya yolu YA DA içeriği
#                        (GitHub Actions secret). Parolasız olmalı (BatchMode).
#   AUR_KNOWN_HOSTS      (isteğe bağlı) aur.archlinux.org known_hosts satır(lar)ı. Verilmezse
#                        ssh-keyscan ile alınır ve AUR'un yayımladığı Ed25519 parmak iziyle doğrulanır.
#   AUR_ALLOW_SKIP=1     sha256sums=('SKIP') ile göndermeye izin ver (ÖNERİLMEZ; varsayılan: reddet)
#   AUR_GIT_URL          hedef depo (varsayılan: ssh://aur@aur.archlinux.org/<APP_NAME>.git)
#
# Adımlar:
#   1) PKGBUILD pkgver = metadata.env VERSION denetimi
#   2) AUR deposu geçici dizine klonlanır (yeni paket adı için boş depo gelir)
#   3) PKGBUILD kopyalanır; sha256sums 'SKIP' ise updpkgsums (pacman-contrib) GitHub etiket arşivini
#      (v<VERSION> etiketi GitHub'da OLMALI) indirip gerçek SHA256'yı yazar; arşivin yerleşimi
#      (<APP_NAME>-<VERSION>/main.py + packaging/common/install.sh) ve makepkg --verifysource denetlenir
#   4) makepkg --printsrcinfo > .SRCINFO
#   5) commit (yazar: metadata.env bakımcısı) + git push origin HEAD:master
# Kök olarak çalışmaz (makepkg --printsrcinfo ve updpkgsums kökü reddeder; CI'da 'builder').
# Çıkış kodları: 0 başarı (ya da değişiklik yok), 1 hata, 77 anahtar/araç yok (atlandı).

set -euo pipefail
export LC_ALL=C

log()  { printf '[aur/publish] %s\n' "$*" >&2; }
warn() { printf '[aur/publish] UYARI: %s\n' "$*" >&2; }
die()  { printf '[aur/publish] HATA: %s\n' "$*" >&2; exit 1; }
skip() { printf '[aur/publish] ATLANDI: %s\n' "$*" >&2; exit 77; }
have() { command -v "$1" >/dev/null 2>&1; }

# AUR'un yayımladığı ana makine anahtarı parmak izi (https://aur.archlinux.org/ ana sayfası, 2026-11-28)
AUR_ED25519_FP='SHA256:RFzBCUItH9LZS0cKB5UE6ceAYhBD5C8GeOBip8Z11+4'

dry_run=0
while [ $# -gt 0 ]; do
    case $1 in
        --dry-run) dry_run=1 ;;
        -h|--help) sed -n '2,30p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "bilinmeyen argüman: $1" ;;
    esac
    shift
done

if [ -z "${AUR_SSH_PRIVATE_KEY:-}" ]; then
    skip "AUR_SSH_PRIVATE_KEY tanımlı değil (özel anahtar dosya yolu ya da içeriği) — AUR'a gönderim yapılmadı."
fi

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
pkg_dir=$(cd -- "$script_dir/.." && pwd -P)
common=$pkg_dir/common
# shellcheck source=../common/metadata.env
. "$common/metadata.env"

for t in git ssh ssh-keygen makepkg bsdtar; do
    have "$t" || skip "'$t' bulunamadı (gerekli: git openssh pacman libarchive)"
done
[ "$(id -u)" -ne 0 ] || die "kök olarak çalıştırılamaz (makepkg kökü reddeder); 'builder' gibi bir kullanıcıyla çalıştırın"

pkgbuild=$script_dir/PKGBUILD
[ -f "$pkgbuild" ] || die "PKGBUILD bulunamadı: $pkgbuild"
bash -n "$pkgbuild" || die "PKGBUILD sözdizimi hatalı"
pkgver=$(sed -n "s/^pkgver=['\"]\{0,1\}\([^'\"]*\)['\"]\{0,1\}\$/\1/p" "$pkgbuild" | head -n 1)
pkgrel=$(sed -n "s/^pkgrel=['\"]\{0,1\}\([^'\"]*\)['\"]\{0,1\}\$/\1/p" "$pkgbuild" | head -n 1)
[ "$pkgver" = "$VERSION" ] || die "PKGBUILD pkgver=$pkgver, metadata.env VERSION=$VERSION"
git_url=${AUR_GIT_URL:-ssh://aur@aur.archlinux.org/$APP_NAME.git}

# ---------------------------------------------------------------- geçici alan (anahtar içerir)
umask 077
tmp=$(mktemp -d "${TMPDIR:-/tmp}/epson-tool-aur-publish.XXXXXX") || die "geçici dizin oluşturulamadı"
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 1' INT TERM HUP

keyfile=$tmp/id_aur
if [ -f "$AUR_SSH_PRIVATE_KEY" ]; then
    cp -- "$AUR_SSH_PRIVATE_KEY" "$keyfile"
else
    printf '%s\n' "$AUR_SSH_PRIVATE_KEY" > "$keyfile"
fi
chmod 0600 "$keyfile"
ssh-keygen -y -f "$keyfile" >/dev/null 2>&1 \
    || die "AUR_SSH_PRIVATE_KEY geçerli, parolasız bir OpenSSH özel anahtarı değil"

kh=$tmp/known_hosts
if [ -n "${AUR_KNOWN_HOSTS:-}" ]; then
    printf '%s\n' "$AUR_KNOWN_HOSTS" > "$kh"
else
    have ssh-keyscan || skip "ssh-keyscan bulunamadı (AUR_KNOWN_HOSTS verin)"
    ssh-keyscan -t ed25519 aur.archlinux.org > "$kh" 2>/dev/null || die "ssh-keyscan aur.archlinux.org başarısız"
    fp=$(ssh-keygen -lf "$kh" | awk 'NR == 1 { print $2 }')
    [ "$fp" = "$AUR_ED25519_FP" ] || die "aur.archlinux.org Ed25519 parmak izi beklenmedik: '$fp' (beklenen $AUR_ED25519_FP)"
    log "AUR ana makine anahtarı doğrulandı: $fp"
fi
export GIT_SSH_COMMAND="ssh -i '$keyfile' -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes -o UserKnownHostsFile='$kh'"
umask 022

# ---------------------------------------------------------------- klon + dosyalar
repo=$tmp/aur
log "klonlanıyor: $git_url"
git clone -q "$git_url" "$repo" || die "git clone başarısız: $git_url"
cp -- "$pkgbuild" "$repo/PKGBUILD"

if grep -Eq "^sha256sums=\(.*SKIP" "$repo/PKGBUILD"; then
    if [ "${AUR_ALLOW_SKIP:-0}" = 1 ]; then
        warn "sha256sums SKIP olarak gönderilecek (AUR_ALLOW_SKIP=1)"
    else
        have updpkgsums || skip "sha256sums SKIP ve updpkgsums bulunamadı (pacman-contrib); gerçek sağlama toplamı yazılamıyor"
        log "updpkgsums: GitHub etiket arşivi indiriliyor (v$pkgver etiketi GitHub'da olmalı)"
        mkdir -p -- "$tmp/src"
        (cd "$repo" && SRCDEST="$tmp/src" updpkgsums) >&2 || die "updpkgsums başarısız (v$pkgver etiketi GitHub'da var mı?)"
        ! grep -Eq "^sha256sums=\(.*SKIP" "$repo/PKGBUILD" || die "updpkgsums sonrası hâlâ SKIP var"
        arc=$tmp/src/$APP_NAME-$pkgver.tar.gz
        [ -f "$arc" ] || die "indirilen arşiv bulunamadı: $arc"
        listing=$(bsdtar -tzf "$arc") || die "arşiv okunamadı: $arc"
        for need in "$APP_NAME-$pkgver/main.py" "$APP_NAME-$pkgver/packaging/common/install.sh" "$APP_NAME-$pkgver/packaging/common/LICENSE"; do
            grep -qxF "$need" <<< "$listing" || die "GitHub arşivinde beklenen dosya yok: $need"
        done
        (cd "$repo" && SRCDEST="$tmp/src" makepkg --verifysource --noconfirm) >&2 || die "makepkg --verifysource başarısız"
        log "sha256sums güncellendi; depodaki packaging/aur/PKGBUILD'e de işlemeniz önerilir:"
        diff -u "$pkgbuild" "$repo/PKGBUILD" >&2 || true
    fi
fi

(cd "$repo" && makepkg --printsrcinfo > .SRCINFO) || die "makepkg --printsrcinfo başarısız"

# ---------------------------------------------------------------- commit + push
git -C "$repo" add PKGBUILD .SRCINFO
if git -C "$repo" diff --cached --quiet; then
    log "AUR deposunda değişiklik yok ($pkgver-$pkgrel zaten yayında)"
    exit 0
fi
if git -C "$repo" rev-parse -q --verify HEAD >/dev/null; then
    msg="Update to $pkgver-$pkgrel"
else
    msg="Initial import: $pkgver-$pkgrel"
fi
git -C "$repo" -c user.name="$MAINTAINER_NAME" -c user.email="$MAINTAINER_EMAIL" commit -q -m "$msg"
git -C "$repo" --no-pager show --stat HEAD >&2

if [ "$dry_run" -eq 1 ]; then
    log "--dry-run: push YAPILMADI ($git_url)"
    exit 0
fi
git -C "$repo" push origin HEAD:master >&2 || die "git push başarısız"
log "yayımlandı: https://aur.archlinux.org/packages/$APP_NAME ($pkgver-$pkgrel)"
