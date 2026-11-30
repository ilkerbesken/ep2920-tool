# ET-2920

**[English](README.md) | Türkçe**

Epson ET-2920 cihazları için masaüstü kontrol paneli: Linux'ta tek bir açık temalı, modern PyQt6 penceresinden yazdırın, tarayın, kopyalayın, mürekkep seviyelerini görün ve bakım işlemlerini çalıştırın.

![Platform: Linux](https://img.shields.io/badge/platform-Linux-informational)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![Qt: PyQt6](https://img.shields.io/badge/Qt-PyQt6-41cd52)
![Lisans: GPL-3.0-or-later](https://img.shields.io/badge/lisans-GPL--3.0--or--later-blue)

> **Yasal uyarı.** ET-2920, **resmi olmayan, bağımsız bir topluluk projesidir**. Seiko Epson Corporation ile hiçbir bağlantısı yoktur; onun tarafından onaylanmamış, desteklenmemiş veya sponsor edilmemiştir. "Epson" ve "EcoTank", Seiko Epson Corporation'ın ticari markalarıdır; burada yalnızca uyumlu cihazı tanımlamak için kullanılmıştır. Projede Epson logosu, Epson'a ait özel tasarım ya da Epson yazılımı kullanılmamıştır; yazıcıyla standart CUPS, SANE ve SNMP üzerinden konuşur.

<!-- Ekran görüntüleri sonradan eklenecek: PNG dosyalarını docs/screenshots/ altına koyun -->
![Yazdır sayfası](docs/screenshots/print.png)

## İçindekiler

- [Özellikler](#özellikler)
- [Ekran görüntüleri](#ekran-görüntüleri)
- [Gereksinimler](#gereksinimler)
- [Kurulum](#kurulum)
- [Kullanım](#kullanım)
- [Mimari](#mimari)
- [Katkı](#katkı)
- [Sorun giderme](#sorun-giderme)
- [Sürümler ve CI](#sürümler-ve-ci)
- [Değişiklikler](#değişiklikler)
- [SSS](#sss)
- [Lisans](#lisans)
- [Yasal uyarı](#yasal-uyarı)

## Özellikler

- **Yazdır** – PDF, PNG/JPEG, TXT, ODT veya DOCX dosyasını sürükleyip bırakın (ya da seçin); yazıcı, kopya sayısı, kağıt boyutu (A4, A5, A3, Letter, Legal), yön, baskı kalitesi (75–2400 DPI ön ayarları; CUPS taslak/normal/en iyi değerlerine eşlenir) ve çift taraflı seçeneklerini belirleyin. Yazdırma CUPS (`pycups`) üzerinden yapılır.
- **Tara** – SANE (`scanimage`, `sane-airscan`/eSCL ağ tarayıcılarıyla çalışır) ile çok sayfalı tarama. Çözünürlük (75–1200 DPI), renk modu (renkli, gri tonlama, siyah beyaz), sayfa boyutu ve başlangıç gecikmesi seçilir. Her sayfayı kırpabilir, döndürebilir, görüntü ayarlarını değiştirebilir ve sayfa sırasını düzenleyebilirsiniz (çift taraflı birleştirme yardımcıları dahil). Çok sayfalı **PDF**, **PNG** veya **JPEG** olarak kaydedilir.
- **Kopyala** – yazıcı, kopya sayısı ve kalite seçimiyle adım adım tara → yazdır akışı.
- **Bakım** – nozul kontrol sayfası yazdırma, kafa temizleme (mürekkep harcar) ve hizalama sayfası yazdırma.
- **Mürekkep seviyeleri** – SNMP (Printer-MIB) ile okunur, bir pencerede gösterilir; durum çubuğunda uyarı noktası bulunur. Yazıcı IP'si `avahi-browse` (mDNS) ile bulunur; olmazsa CUPS `device-uri` kullanılır.
- **Komut paleti** – `Ctrl+K` ile herhangi bir sayfaya geçin veya sık işlemleri çalıştırın.
- **Toast bildirimleri** ve animasyonlu, shadcn tarzı açık tema.
- **Dil** – Türkçe / İngilizce (TR | EN) seçimi; değişikliğin uygulanması için uygulama yeniden başlar.

> Arayüz özgün olarak Türkçe yazılmıştır; TR/EN dil seçeneği geliştirme sürümünde kullanıma sunulmaktadır.

## Ekran görüntüleri

<!-- Ekran görüntüleri sonradan eklenecek -->

| Yazdır | Tara |
|---|---|
| ![Yazdır](docs/screenshots/print.png) | ![Tara](docs/screenshots/scan.png) |
| **Kopyala** | **Bakım** |
| ![Kopyala](docs/screenshots/copy.png) | ![Bakım](docs/screenshots/maintenance.png) |

![Komut paleti](docs/screenshots/palette.png)

## Gereksinimler

**Python paketleri**

| Paket | Ne için |
|---|---|
| PyQt6 | tüm arayüz (zorunlu; olmadan uygulama açılmaz) |
| Pillow | tarama önizlemesi, kırpma/parlaklık, PDF/PNG/JPEG kaydetme, kopyalama |
| pycups | yazıcı kuyrukları, yazdırma, kafa temizleme test sayfası |
| python-sane | tarama desteği için açılış denetimi (eksikse kurulum ekranı gösterilir) |

**Sistem araçları** (alt süreç olarak çağrılır)

| Araç | Ne için |
|---|---|
| `scanimage` (SANE) | tarayıcıyı bulma ve tarama |
| `snmpwalk` (net-snmp) | mürekkep seviyeleri |
| `avahi-browse` (Avahi) | yazıcı IP'sini bulma |
| `lp` (CUPS istemcisi) | nozul kontrol ve hizalama sayfaları |
| CUPS sunucusu (`cupsd`) | yazdırma kuyrukları (yerel veya uzak) |
| `sane-airscan` (önerilir) | eSCL/WSD ağ tarayıcı sürücüsü |

Bakım test sayfaları `/usr/share/cups/data/testprint` dosyasını kullanır; bu dosyayı `libcupsfilters` (Arch/Fedora) veya `cups-filters` / `libcupsfilters2-common` (Debian/Ubuntu) paketi sağlar.

**Bağımlılıkları kurma**

```sh
# Arch / CachyOS / Manjaro
sudo pacman -S python python-pyqt6 python-pillow python-pycups python-sane \
    sane net-snmp avahi cups libcupsfilters sane-airscan
```

```sh
# Debian / Ubuntu
sudo apt install python3 python3-pyqt6 python3-pil python3-cups python3-sane \
    sane-utils snmp avahi-utils cups cups-client cups-filters sane-airscan
```

```sh
# Fedora
sudo dnf install python3 python3-pyqt6 python3-pillow python3-cups python3-sane \
    sane-backends net-snmp-utils avahi-tools cups cups-client libcupsfilters sane-airscan
```

Doğrulama notlarıyla tam eşleme tablosu: [packaging/common/DEPENDENCIES.md](packaging/common/DEPENDENCIES.md).

## Kurulum

Sürüm dosyaları uygulama adıyla (`et-2920`) adlandırılır. Sisteminize uygun olanı projenin Releases sayfasından indirin.

### Kaynaktan çalıştırma

```sh
git clone <depo-adresi>
cd <depo-dizini>
python main.py
```

### AppImage

```sh
chmod +x et-2920-1.0.1-x86_64.AppImage
./et-2920-1.0.1-x86_64.AppImage
```

### Debian / Ubuntu (`.deb`)

```sh
sudo apt install ./et-2920_1.0.1-1_all.deb
```

### Fedora / openSUSE (`.rpm`)

```sh
sudo dnf install ./et-2920-1.0.1-1.noarch.rpm
```

### Arch Linux (AUR / yerel paket)

```sh
sudo pacman -U et-2920-1.0.1-1-any.pkg.tar.zst
```

AUR `PKGBUILD` dosyası [packaging/aur/](packaging/aur/) içindedir.

### Flatpak

```sh
flatpak install --user io.github.ilkerbesken.Et2920.flatpak
flatpak run io.github.ilkerbesken.Et2920
```

> Flatpak uyarısı: bakım test sayfaları `/usr/share/cups/data/testprint` dosyasını okur; bu dosya Flatpak çalışma ortamında bulunmadığından nozul kontrol / hizalama orada çalışmayabilir. Bkz. [packaging/common/DEPENDENCIES.md](packaging/common/DEPENDENCIES.md).

### Paketleri kendiniz derleme

```sh
./packaging/build-all.sh                  # kaynak arşivi + tüm formatlar + tutarlılık denetimi
./packaging/build-all.sh --only deb,rpm   # yalnızca seçilen formatlar
```

Çıktılar `packaging/dist/` içine yazılır. Gerekli araçları olmayan format atlanır. Format ayrıntıları: [packaging/README.md](packaging/README.md).

## Kullanım

**İlk çalıştırma.** Yazıcıyı açın, bilgisayarınızla aynı ağda olduğundan emin olun ve uygulamayı başlatın. Durum çubuğu algılanan yazıcıyı ve bağlantı durumunu gösterir. `python-sane` eksikse bir kurulum ekranı, onu kurmayı ya da taramasız devam etmeyi önerir.

**Yazıcıyı bulma.** Uygulama CUPS kuyruklarını listeler ve adında "epson" veya "ET" geçeni tercih eder. Mürekkep seviyeleri için IP, `avahi-browse -rp _ipp._tcp` ile bulunur; olmazsa CUPS `device-uri` kullanılır, ardından `snmpwalk -v1 -c public` ile sorgulanır.

**Sayfalar**

1. **Yazdır** – dosyayı bırakma alanına sürükleyin (veya tıklayın), seçenekleri belirleyin, *Yazdır*'a basın.
2. **Tara** – çözünürlük/renk/sayfa boyutunu seçin, *Yeni Sayfa Tara*'ya basın; tekrarlayın veya *Sayfa Ekle*; sayfaları düzenleyin; *Tümünü Kaydet* ile PDF/PNG/JPEG kaydedin.
3. **Kopyala** – yazıcı, kopya sayısı ve kaliteyi seçip *Kopyalamaya Başla*'ya basın (önce tarar, sonra yazdırır).
4. **Bakım** – nozul kontrol sayfası, kafa temizleme (mürekkep harcar), hizalama sayfası.
5. **Mürekkep** – durum çubuğundaki *Mürekkep* düğmesi seviye penceresini açar.

**Klavye kısayolları**

| Kısayol | İşlev |
|---|---|
| `Ctrl+K` | komut paletini açar (sayfaya git, yazdırılacak dosya seç, yazıcıları yenile, bakım işlemlerini çalıştır) |

**Dil.** Dil seçeneğinden TR veya EN'yi seçin; uygulama değişikliği uygulamak için yeniden başlar.

## Mimari

```
.
├── main.py                 # tüm uygulama (tek dosya, PyQt6)
├── CLAUDE.md               # proje kuralları
├── packaging/              # AppImage, deb, rpm, AUR, Flatpak derleme betikleri
│   ├── build-all.sh
│   ├── common/             # metadata.env, launcher, desktop/metainfo, simgeler, LICENSE
│   ├── appimage/ deb/ rpm/ aur/ flatpak/
│   └── dist/               # derleme çıktıları
├── .github/workflows/      # build.yml, release.yml, aur-publish.yml
└── docs/screenshots/       # ekran görüntüleri (eklenecek)
```

`main.py` içindeki ana sınıflar:

| Alan | Sınıflar |
|---|---|
| Pencere ve kabuk | `MainWindow`, `SidebarNav`, `StatusBar`, `StatusDot`, `SetupScreen` |
| Sayfalar | `PrintPage`, `ScanPage`, `CopyPage`, `MaintenancePage` |
| Tarama düzenleme | `PageThumb`, `PageEditDialog`, `CropOverlay` |
| Mürekkep | `InkLevelWidget` |
| Arka plan işleri | `PrintWorker`, `ScanWorker`, `MaintenanceWorker`, `InstallWorker` (hepsi `QThread`) |
| Tasarım sistemi | dosya başındaki renk/yarıçap/hareket token'ları; `Button`, `Switch`, `RoundCheckBox`, `StyledComboBox`, `CounterWidget`, `DropZone`, `AnimatedNumber`, `ShimmerBar`, `Toast`, `CommandPalette` |

Tasarım sistemi, her sayfa için (yazdır, tara, kopyala, bakım) ayrı vurgu rengi olan zinc nötr bir açık temadır ve yumuşatılmış animasyonlar kullanır.

## Katkı

1. Depoyu fork'layıp klonlayın.
2. [Gereksinimleri](#gereksinimler) kurun ve `python main.py` çalıştırın.
3. Değişiklikleri odaklı tutun ve çevredeki kodun stilini izleyin (tek dosya, token tabanlı renkler, token bloğu dışında sabit renk yok).
4. Commit'ten önce sözdizimini denetleyin:

   ```sh
   python -c "import ast; ast.parse(open('main.py').read())"
   ```

5. Paketlemeye dokunduysanız `./packaging/common/check-consistency.sh` çalıştırın.
6. Değişikliği anlatan bir pull request açın; arayüz değişikliklerinde ekran görüntüsü ekleyin.

Adlandırma notu: kullanıcıya görünen adlar, paketler ve çıktı dosyaları `et-2920` kullanır; üreticinin adı yalnızca bu README'de geçer.

## Sorun giderme

- **"CUPS bulunamadı" / yazıcı listelenmiyor** – CUPS'ı kurup başlatın (`sudo systemctl enable --now cups`) ve yazıcıyı ekleyin (`http://localhost:631`). `python-pycups` kurulu olmalı.
- **"Tarayıcı bulunamadı"** – yazıcı açık ve aynı ağda olmalı. `scanimage -L` çıktısına bakın. eSCL ağ taraması için `sane-airscan` kurun; `scanimage` kurulu olmalı.
- **Mürekkep seviyeleri "bilinmiyor" / "?"** – `snmpwalk` ve `avahi-browse` kurun; yazıcının SNMP v1'e (community `public`) yanıt verdiğini denetleyin: `snmpwalk -v1 -c public <yazici-ip> 1.3.6.1.2.1.43.11.1.1.9`.
- **python-sane kurulum ekranı** – dağıtımınız için `python-sane` / `python3-sane` kurun. Uygulama içi kurucu yalnızca Arch'ı destekler (`pkexec pacman`, yedek `paru`).
- **Nozul kontrol / hizalama başarısız** – `lp`'nin kurulu ve `/usr/share/cups/data/testprint` dosyasının mevcut olduğundan emin olun ([Gereksinimler](#gereksinimler)).
- **Yazdırma başarısız** – `lpstat -p -d` çalıştırıp kuyruğun etkin ve duraklatılmamış olduğunu denetleyin.

## Sürümler ve CI

[packaging/common/metadata.env](packaging/common/metadata.env) içindeki `VERSION` ile eşleşen bir `vX.Y.Z` etiketi gönderildiğinde `.github/workflows/release.yml` çalışır, tüm paketleri derler ve GitHub Release'e ekler. `build.yml` her push ve pull request'te paketleri derler; `aur-publish.yml` AUR paketini yayımlar.

## Değişiklikler

### 1.0.1 (2026-11-30)

- Yeni açık arayüz
- Komut paleti (Ctrl+K)
- Toast bildirimleri ve animasyonlu sayaçlar
- Türkçe / İngilizce dil seçeneği
- Açılır liste (dropdown) düzeltmeleri
- Paket ve uygulama kimlikleri `et-2920` / `io.github.ilkerbesken.Et2920` olarak yenilendi

### 1.0.0 (2026-11-28)

- İlk paketlenmiş sürüm

## SSS

**Başka yazıcılarla çalışır mı?** Epson ET-2920 cihazları için tasarlanmıştır. Diğer CUPS/SANE yazıcıları kısmen çalışabilir ancak denenmemiştir.

**Epson sürücü ya da yazılımı gerekir mi?** Hayır. Yalnızca CUPS, SANE ve SNMP kullanır.

**Windows veya macOS'ta çalışır mı?** Hayır, Linux'u hedefler.

**Uygulama neden tek dosya?** Paketlemeyi basit tutar; bkz. [Mimari](#mimari).

## Lisans

Paketleme dizini GNU Genel Kamu Lisansı v3 metnini ([packaging/common/LICENSE](packaging/common/LICENSE)) içerir ve paket metaverisi `GPL-3.0-or-later` bildirir. Depo köküne henüz bir `LICENSE` dosyası eklenmemiştir. <!-- License: TBD — onaylayıp kök dizine LICENSE ekleyin. -->

## Yasal uyarı

ET-2920 resmi olmayan, bağımsız bir topluluk projesidir. Seiko Epson Corporation ile bağlantılı değildir; onun tarafından yetkilendirilmemiş, onaylanmamış veya sponsor edilmemiştir. Epson ve EcoTank, Seiko Epson Corporation'ın ticari markalarıdır ve burada yalnızca uyumlu cihazı belirtmek için kullanılmıştır. Epson logosu, özel tasarımı veya yazılımı içermez. Kullanım sorumluluğu size aittir; kafa temizleme gibi bakım işlevleri mürekkep harcar.
