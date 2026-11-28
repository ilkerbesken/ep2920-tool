# Flatpak paketi (.flatpak)

`build.sh`, ortak kaynak arşivinden tek dosyalık bir Flatpak bundle üretir:

```
packaging/dist/io.github.ilkerbesken.Ep2920Tool.flatpak
```

Manifest `packaging/flatpak/io.github.ilkerbesken.Ep2920Tool.yml` dosyasıdır; `runtime`/`sdk`
`org.freedesktop.Platform`/`org.freedesktop.Sdk` **24.08**, `command` ise `epson-tool`'dur.
Sürüm, APP_ID, bakımcı ve lisans `packaging/common/metadata.env`'den okunur; uygulama dosyaları
doğrudan `packaging/common/install.sh --prefix=/app --destdir=` ile kurulur (dosya listesi bu
dizinde çoğaltılmaz). Kaynak arşivi `epson-tool-1.0.0.tar.gz` `packaging/common/build-source.sh`
çıktısıdır.

| Dosya | Ne |
|---|---|
| `io.github.ilkerbesken.Ep2920Tool.yml` | flatpak-builder manifesti (izinler, pip modülleri, uygulama) |
| `build.sh` | statik doğrulama → source arşivi → flatpak-builder → `build-bundle` → doğrulama |
| `README.md` | bu dosya |

## Kullanım

```sh
./packaging/flatpak/build.sh                 # yerel araçlar varsa bundle üretir; yoksa 77
FLATPAK_OFFLINE=0 ./packaging/flatpak/build.sh   # ilk derlemede PyPI kaynaklarını indirir
./packaging/build-all.sh --only flatpak      # toplu betik üzerinden
```

Kurulum (hedef sistemde, bu betik yapmaz):

```sh
flatpak install --user ./packaging/dist/io.github.ilkerbesken.Ep2920Tool.flatpak
flatpak run io.github.ilkerbesken.Ep2920Tool
```

Stdout'a yalnızca `<sha256>  <bundle-adı>` satırı yazılır; ilerleme ve doğrulama çıktısı stderr'dedir.
Gerekli araç ya da runtime yoksa çıkış kodu **77** (atlandı), hata **1**. Betik GUI başlatmaz,
`flatpak run` çağırmaz ve yayın yapmaz.

## Ne yapar

1. `metadata.env`'i okur; manifesti doğrular: PyYAML kuruluysa YAML ağacı (app-id, runtime, SDK,
   finish-args, modül adları, `install.sh` çağrısı, yerel kaynak yolu), yoksa aynı kuralların metin
   denetimi. Bu adım çevrimdışıdır ve hiçbir şey indirmez.
2. `packaging/dist/epson-tool-1.0.0.tar.gz` varsa `.sha256` ile doğrulanır; yoksa
   `common/build-source.sh` ile üretilir.
3. `flatpak`, `flatpak-builder` ve `org.freedesktop.Platform//24.08` + `org.freedesktop.Sdk//24.08`
   yerel olarak yoksa net mesajla **77** döner (CI'da kurulur; betik kendisi `flatpak install`
   yapmaz).
4. `packaging/.build/flatpak/{build,repo,state}` altında `flatpak-builder --force-clean --repo …`
   çalıştırır. `SOURCE_DATE_EPOCH = metadata.env RELEASE_EPOCH` ve `--override-source-date-epoch`
   tekrarlanabilirlik içindir. Varsayılan `FLATPAK_OFFLINE=1` → `--disable-download`; ilk derlemede
   kaynak önbelleği boşsa `FLATPAK_OFFLINE=0` gerekir.
5. `flatpak build-bundle` ile tek dosya bundle üretir; `flatpak bundle-info` çıktısında ID ve
   runtime dalını doğrular, SHA256'yı stdout'a yazar.

## Manifest özeti

| Bölüm | Değer / gerekçe |
|---|---|
| Python | `python3` modülü (SDK'daki python3 + pip3 doğrulaması); pip kurulumları `--prefix=/app --no-deps` |
| PyQt6 | `pyqt6-qt6` 6.12.1 + `pyqt6-sip` 13.13.1 + `pyqt6` 6.12.1; tekerlekler SHA256 sabitli, `x86_64`/`aarch64` |
| Pillow | `pillow` 13.0.0 (CPython 3.12 manylinux tekerleği; SHA256 sabitli) |
| CUPS | `pycups` 2.0.4 sdist + `--socket=cups` + `--filesystem=/run/cups:ro` |
| SANE | ham USB için `--device=usb` ve USB portalı için `--usb=all`; tarama çıktıları `xdg-{documents,download,pictures}` |
| D-Bus | `--system-talk-name=org.freedesktop.Avahi` (IP bulma), `--talk-name=org.freedesktop.portal.*` (dosya seçici) |
| GUI | `--socket=wayland` + `--socket=fallback-x11`, `--share=ipc`, `--device=dri` |
| Ağ | `--share=network` — SNMP mürekkep seviyesi ve eSCL/WSD ağ taraması |
| Uygulama | `packaging/common/install.sh --prefix=/app --destdir=` + `LICENSE`; launcher `/app/bin/epson-tool` |

`install.sh` düzeni sayesinde launcher `main.py`'yi `/app/share/epson-tool/main.py` içinde bulur;
`epson-tool --version` ve `--selftest` bu dizinde çalışır (GUI açılmaz).

## CI ön koşulları

- Konteyner: `debian:stable` veya `fedora:latest` (Flatpak 1.15.11+; `--usb`/`--device=usb` için).
- Paketler: `flatpak flatpak-builder` + `tar gzip coreutils findutils`. PyYAML **isteğe bağlı**;
  yoksa build.sh metin denetimine düşer.
- Runtime'lar derlemeden önce kurulmalı (betik ağ kullanmaz):

```sh
flatpak install -y flathub org.freedesktop.Platform//24.08 org.freedesktop.Sdk//24.08
FLATPAK_OFFLINE=0 CI=true ./packaging/flatpak/build.sh
```

- İlk derlemede PyPI tekerlekleri `packaging/.build/flatpak/state/downloads/` altına önbelleğe alınır;
  sonraki derlemeler `FLATPAK_OFFLINE=1` (varsayılan) ile çalışır.

## Bilinen sınırlamalar

- Bu makinede `flatpak` 1.18.4 kurulu ama **`flatpak-builder` yok**; ayrıca yalnızca
  `org.freedesktop.Platform//25.08` var, 24.08 yok. Bu yüzden bundle **yerelde üretilmedi**: manifest
  ve kaynak arşivi çevrimdışı doğrulandı, `build.sh` **77** döndü. Gerçek derleme CI'da doğrulanacak.
- Manifest `pycups` için C derlemesi yapar: SDK'da `libcups` başlıkları bulunmalıdır; bulunmazsa
  manifest'e bir CUPS geliştirme modülü eklenmelidir.
- `python-sane` modülü manifeste eklenmedi: derleme için `sane-backends` başlıkları gerekir.
  Bu nedenle açılışta `SetupScreen` görünebilir; "Kur" düğmesinin `pkexec pacman` yolu Flatpak'ta
  çalışmaz, "Atla" seçilmelidir. Tarama otomatik çalışmaz.
- `main.py` sabit yollar kullanır: `/usr/share/cups/data/testprint` (nozzle check/hizalama) ve
  `lp`/`snmpwalk`/`scanimage` komutları Flatpak sandbox'ında yoktur. Bu işlevler için `main.py`
  değişikliği gerekir; bu paket `main.py`'ye dokunmaz.
- Yalnızca `x86_64` ve `aarch64` tekerlekleri tanımlıdır; diğer mimarilerde betik 77 döner.
- Bundle imzalanmaz ve Flathub'a gönderilmez; dağıtım için ayrı bir onay/remote gerekir.
