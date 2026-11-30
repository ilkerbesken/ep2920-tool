# et-2920 — Bağımlılık eşleme tablosu

Kaynak: `main.py` (salt okunarak incelendi; değiştirilmedi). Doğrulama tarihi: 2026-11-28.
Bu dosya deb / rpm / AUR / AppImage / Flatpak paketlerinin bağımlılık listelerinin **tek referansıdır**.

## 1. main.py'nin gerçekte kullandıkları

| Gereksinim | main.py'de nerede | Ne için |
|---|---|---|
| Python 3 | tüm dosya, `main()` (3166) | yorumlayıcı. Sözdizimi 3.6+ ile ayrıştırılabiliyor; pratik alt sınırı PyQt6 belirler (≥ 3.8 önerilir) |
| PyQt6 (QtWidgets, QtCore, QtGui) | 8–16 (modül düzeyinde, korumasız) | tüm arayüz. **Yoksa uygulama hiç açılmaz** |
| Pillow (`PIL`) | 450, 1578 ve görüntü işleme yolları (gecikmeli import) | tarama sonucu açma, kırpma/parlaklık, PDF/PNG/JPEG kaydetme, kopyalama |
| pycups (`import cups`) | 18–22 (`try`, `CUPS_AVAILABLE`) | yazdırma (`printFile`), yazıcı listesi, "kafa temizleme" (`printTestPage`), durum çubuğu |
| python-sane (`import sane`) | 24–28 (`try`, `SANE_AVAILABLE`), 3148–3159, 3179 | **Yalnızca kapı denetimi**: modül API'si hiç çağrılmıyor. Yoksa açılışta `SetupScreen` gösterilir ve "Kur" düğmesi `pkexec pacman -S python-sane` (yedek: `paru`) çalıştırır (3042–3071) |
| `scanimage` | `_find_scanner` (415–435), `ScanWorker` (468–491) | tarayıcı bulma (`scanimage -L`) ve tarama. Asıl tarama bağımlılığı budur |
| `snmpwalk` | `InkLevelWidget._get_ink_levels` (2534–2573), `StatusBar._check_printer` (2706–2716) | mürekkep seviyeleri (Printer-MIB, SNMP v1, community `public`) |
| `avahi-browse` | `InkLevelWidget._resolve_printer_ip` (2575–2589), `StatusBar._check_printer` (2696–2705) | yazıcı IP'sini mDNS ile bulma (yedek: CUPS `device-uri`) |
| `lp` | `MaintenanceWorker` (2829–2849) | nozzle kontrolü / kafa hizalama sayfası yazdırma |
| `/usr/share/cups/data/testprint` | `MaintenanceWorker` (2831, 2845) — **sabit yol** | `lp` ile gönderilen test sayfası |
| `pkexec`, `pacman`, `paru` | `InstallWorker` (3049–3063) | yalnızca python-sane eksikken (paketlenmiş sürümde hiç çalışmamalı) |
| CUPS sunucusu (cupsd) | pycups `Connection()` | yazdırma kuyrukları; yerel ya da ağdaki sunucu |
| SANE sürücüsü: `sane-airscan` (eSCL/WSD) veya üretici SANE arka uçları/`escl` | `_find_scanner` "üretici adı/airscan/escl" arar | ağ tarayıcısının görünmesi |
| xdg-desktop-portal | `QFileDialog` (774, 1022, 2139) | yalnızca Flatpak'ta dosya seçimi için (yerel paketlerde gerekmez) |

Çalışma zamanında yazılan dosyalar: yalnızca `tempfile.NamedTemporaryFile(suffix=".png")` (`/tmp`) ve kullanıcının
dosya iletişim kutusunda seçtiği yollar. Yapılandırma dosyası / QSettings yok.

## 2. Zorunlu vs önerilen (Requires vs Recommends/Suggests)

Hata yakalama main.py okunarak doğrulandı:
- `_find_scanner`: `try/except Exception` → `None` → kullanıcıya "Tarayıcı bulunamadı" (scanimage hiç yoksa da aynı mesaj; yanıltıcı ama çökmez).
- `ScanWorker.run`: `subprocess.run` `try/except Exception` içinde → hata mesajı.
- `_get_ink_levels`: tüm gövde `try/except Exception` → seviyeler `-1` (bilinmiyor) gösterilir.
- `_resolve_printer_ip`: avahi bloğu `try/except` → CUPS `device-uri`'den IP çıkarmaya düşer.
- `StatusBar._check_printer`: avahi/snmp bloğu `try/except` → uyarı noktası gizlenir.
- `MaintenanceWorker.run`: `try/except Exception` → "[Errno 2] ... 'lp'" ya da `lp` hata çıktısı kullanıcıya gösterilir.

| Bileşen | Karar | Gerekçe |
|---|---|---|
| python3 | **Requires** | yorumlayıcı |
| PyQt6 (yalnızca QtWidgets/QtCore/QtGui; QtSvg gerekmez) | **Requires** | korumasız modül düzeyi import |
| Pillow | **Requires** | tarama/kopya/kaydetme yolları; yoksa çekirdek işlev yok |
| pycups | **Requires** | import korumalı ama yazdırma (ana işlev) tamamen buna bağlı |
| python-sane | **Requires** | API kullanılmıyor, ama yoksa açılışta `SetupScreen` çıkar ve Arch dışı dağıtımlarda anlamsız `pkexec pacman` dener. Paketlenmiş sürümde bu ekran hiç görünmemeli → zorunlu. (python-sane bağımlılık olarak libsane/sane-backends'i de çeker) |
| `scanimage` (sane-backends / sane-utils) | **Recommends** (Arch: zorunlu, aşağıya bkz.) | tarama/kopyalama için **işlevsel olarak gerekli**; yoksa yalnızca tarama/kopya çalışmaz, hata yakalanır. Arch'ta `python-sane` zaten `sane`'i (scanimage dahil) çektiğinden fiilen kurulu olur |
| `snmpwalk` (net-snmp / snmp) | **Recommends** | yalnızca mürekkep seviyesi; yoksa "bilinmiyor" gösterilir |
| `avahi-browse` (avahi / avahi-utils) | **Recommends** | IP bulma için; CUPS URI yedeği var |
| `lp` (cups-client) | **Recommends** | yalnızca nozzle kontrol / hizalama; hata kullanıcıya gösterilir |
| `/usr/share/cups/data/testprint` | **Recommends** | `lp` ile aynı özellik; dosyanın paketi dağıtıma göre değişir (aşağıda) |
| `sane-airscan` | **Recommends** (Debian), **Suggests/optdepends** (Arch/rpm geleneğine göre) | ET serisi ağ tarayıcıları için eSCL sürücüsü; üretici SANE arka uçları/`escl` (sane-backends içinde) de çalışabilir |
| CUPS sunucusu (`cups`) | **Suggests** | yazıcı başka makinedeki CUPS'a bağlı olabilir; yerel kurulum dayatılmamalı |
| xdg-desktop-portal | gerekmez (yerel); Flatpak'ta host tarafında | — |

> Arch notu: `pacman` `Recommends` bilmez. Öneri: `depends=(python python-pyqt6 python-pillow python-pycups python-sane)`,
> `optdepends=('net-snmp: mürekkep seviyesi' 'avahi: yazıcı IP bulma' 'cups: lp ve yerel yazdırma' 'libcupsfilters: nozzle/hizalama test sayfası' 'sane-airscan: eSCL ağ tarayıcı sürücüsü')`.
> `sane` (scanimage) `python-sane` üzerinden zaten gelir; açıkça `depends`'e eklemek de zararsızdır.

## 3. Dağıtım paket adları

Durum sütunu: **D** = bu çalışmada doğrulandı (yöntem aşağıda), **d?** = doğrulanmadı.

| Gereksinim | Arch (pacman) | Debian 13 trixie / Ubuntu 24.04–26.04 (apt) | Fedora (dnf) | openSUSE Tumbleweed (zypper) |
|---|---|---|---|---|
| Python 3 | `python` D | `python3` D | `python3` D | `python3` d? |
| PyQt6 | `python-pyqt6` D | `python3-pyqt6` D | `python3-pyqt6-base` (QtWidgets burada) ya da `python3-pyqt6` D; rpm'de `python3dist(pyqt6)` D | `python313-PyQt6` / `python3-PyQt6` d? (Repology: `python3NN-PyQt6`) |
| Pillow | `python-pillow` D | `python3-pil` D | `python3-pillow` / `python3dist(pillow)` D | `python313-Pillow` d? (Repology) |
| pycups | `python-pycups` D | `python3-cups` D | `python3-cups` / `python3dist(pycups)` D (`python3-pycups` YOK) | `python313-pycups` d? (Repology) |
| python-sane | `python-sane` (extra) D | `python3-sane` D | `python3-sane` D | `python313-sane` d? (Repology) |
| `scanimage` | `sane` D | `sane-utils` D | `sane-backends` D | `sane-backends` d? |
| `snmpwalk` | `net-snmp` D | `snmp` D | `net-snmp-utils` D | `net-snmp` d? |
| `avahi-browse` | `avahi` D | `avahi-utils` D | `avahi-tools` D | `avahi-utils` d? |
| `lp` | `cups` D | `cups-client` D | `cups-client` D | `cups-client` d? |
| `/usr/share/cups/data/testprint` | `libcupsfilters` D | trixie: `cups-filters` **veya** `libcupsfilters2-common` D; bookworm: `cups-filters` D; Ubuntu: d? (aynı olması beklenir) | `libcupsfilters` D (`cups-filters`'ta YOK) | `libcupsfilters2` / `cups-filters` d? |
| sane-airscan | `sane-airscan` D | `sane-airscan` D | `sane-airscan` D | `sane-airscan` d? (Repology) |
| CUPS sunucusu | `cups` D | `cups` D | `cups` D | `cups` d? |
| xdg-desktop-portal | `xdg-desktop-portal` D | `xdg-desktop-portal` D | `xdg-desktop-portal` D | `xdg-desktop-portal` d? |

Önerilen alan değerleri (paketler kendi dosyalarına uyarlayabilir):

- **Debian/Ubuntu** (`Architecture: all`):
  `Depends: python3, python3-pyqt6, python3-pil, python3-cups, python3-sane`
  `Recommends: sane-utils, snmp, avahi-utils, cups-client, cups-filters | libcupsfilters2-common, sane-airscan`
  `Suggests: cups`
- **Fedora rpm** (`BuildArch: noarch`):
  `Requires: python3, python3dist(pyqt6), python3dist(pillow), python3dist(pycups), python3-sane`
  `Recommends: sane-backends, net-snmp-utils, avahi-tools, cups-client, libcupsfilters, sane-airscan`
  `Suggests: cups`
  (Not: ilk taslakta geçen `python3-qt6` adı Fedora'da **yok** — mdapi 404.)
- **openSUSE**: Fedora'daki `python3dist(...)` sağlayıcılarının openSUSE'de de üretildiği varsayılıyor (d?).
  `python3-sane` sağlayıcısı ve `testprint` dosyasının paketi doğrulanmadı.

### Doğrulama yöntemi

- Arch: `pacman -Si <paket>` (depo/sürüm) ve `pacman -Qo <dosya>` (dosya sahibi, kurulu sistemde):
  `/usr/bin/lp → cups`, `/usr/share/cups/data/testprint → libcupsfilters`, `/usr/bin/scanimage → sane`,
  `/usr/bin/snmpwalk → net-snmp`, `/usr/bin/avahi-browse → avahi`, PyQt6/PIL/cups/sane modülleri →
  `python-pyqt6`/`python-pillow`/`python-pycups`/`python-sane`. `pacman -F` dosya veritabanı indirilmemiş
  olduğundan kullanılamadı (`-Fy` indirme gerektirir).
- Debian: `packages.debian.org/<suite>/<paket>` sayfaları (trixie + bookworm) ve içerik araması
  (`search?searchon=contents&mode=exactfilename`) ile `lp`, `scanimage`, `snmpwalk`, `avahi-browse`, `testprint`.
- Ubuntu: `packages.ubuntu.com` (noble, resolute) — `python3-pyqt6`, `python3-pil`, `python3-cups`, `python3-sane`,
  `cups-client`, `cups-filters`, `sane-airscan` doğrudan; `sane-utils`, `snmp`, `avahi-utils` site zaman aşımına
  uğradığı için Repology ikili paket listelerinden (ubuntu_24_04 / ubuntu_26_04) doğrulandı.
- Fedora: `mdapi.fedoraproject.org/rawhide/pkg/<paket>` ve `/files/<paket>` (rawhide).
- openSUSE: `software.opensuse.org` bot denetimi (403) nedeniyle erişilemedi; yalnızca Repology kaynak→ikili
  ad listesi görüldü (Tumbleweed). Bu nedenle tüm openSUSE satırları **d?**.

## 4. Flatpak önerisi

Flathub'da `flatpak remote-info` ile görülen güncel dallar (2026-11-28): `org.kde.Platform//6.11`,
`org.kde.Sdk//6.11`, `com.riverbankcomputing.PyQt.BaseApp//6.11` (6.10 dalı da mevcut).

| Gereksinim | Kaynak | Not |
|---|---|---|
| Python 3, Qt6 (Widgets/Gui/Core, Wayland/XCB eklentileri) | runtime `org.kde.Platform` | freedesktop tabanı Python 3 içerir |
| PyQt6 | base `com.riverbankcomputing.PyQt.BaseApp` | `base:` + `base-version:` ile |
| libcups (istemci kitaplığı) | runtime (d?) | pycups derlemesi için başlıklar SDK'da olmalı (d?) |
| Pillow | modül (pip, kaynak ya da wheel — flatpak-pip-generator) | |
| pycups | modül (pip, kaynaktan) | |
| sane-backends (`libsane` + `scanimage` + `escl` + üretici arka uçları) | modül (kaynaktan) | python-sane ve tarama için; `--disable-...` ile küçültülebilir |
| sane-airscan | modül (kaynaktan) | avahi-client, gnutls, libxml2 bağımlılıkları runtime'da (d?) |
| python-sane | modül (pip, kaynaktan; sane-backends'ten sonra) | |
| `snmpwalk` | modül: net-snmp (yalnızca uygulamalar, ajan kapalı) | |
| `avahi-browse` | modül: avahi (yalnızca araçlar) **veya** atla (CUPS URI yedeği var) | host'taki avahi-daemon'a `--system-talk-name=org.freedesktop.Avahi` |
| `lp` + `testprint` | **sorunlu** | `lp` modül olarak derlenebilir; ancak main.py `/usr/share/cups/data/testprint` sabit yolunu kullanır ve Flatpak'ta `/usr` runtime'dır → dosya yok. main.py değişmeden nozzle kontrol/hizalama Flatpak'ta çalışmaz (bkz. rapor önerisi: `printTestPage`) |
| İzinler | `--socket=cups` (yazdırma), `--share=network` (SNMP, eSCL tarama), `--system-talk-name=org.freedesktop.Avahi`, `--socket=wayland`, `--socket=fallback-x11`, `--share=ipc` | dosyalar için portal yeterli (`QFileDialog`) |

İndirme boyutu (kullanıcı onayı gerektirir; `remote-info` 6.10 dalı için): KDE Platform ≈ 392 MB,
PyQt BaseApp ≈ 241 MB; KDE Sdk ayrıca. 6.11 dalının benzer olması beklenir (d?). Bu sistemde kurulu olan
yalnızca `org.freedesktop.Platform//25.08`.

## 5. AppImage önerisi

| Gömülecek | Host'a bırakılacak |
|---|---|
| Python 3 yorumlayıcısı + stdlib | CUPS sunucusu (cupsd) ve kuyruklar |
| PyQt6 + Qt6 kitaplıkları ve platform eklentileri (xcb, wayland) | SANE sürücüleri yapılandırması (`/etc/sane.d`) — gömülü libsane kullanılırsa sürücüler de gömülmeli |
| Pillow (+ kendi .so bağımlılıkları) | `scanimage`, `snmpwalk`, `avahi-browse`, `lp` (subprocess ile PATH'ten çağrılıyor) |
| pycups (+ `libcups.so.2`) | `/usr/share/cups/data/testprint` (sabit yol, host'tan okunur) |
| python-sane (`_sane` + `libsane.so.1`) — açılış ekranını önlemek için **gerekli** | avahi-daemon, glibc, GL/sürücüler, fontconfig (AppImage excludelist) |

Not: `scanimage` host'tan çalışacağı için gömülü `libsane` yalnızca `import sane` denetimini geçmek içindir;
`LD_LIBRARY_PATH` host `scanimage`'ına sızmamalı (AppRun, subprocess ortamını kirletmemeli).
