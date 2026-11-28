# Fedora / openSUSE paketi (.rpm)

| Dosya | Ne |
|---|---|
| `epson-tool.spec` | RPM spec (BuildArch: noarch). `%install` yalnızca `packaging/common/install.sh`'i çağırır |
| `build.sh` | kaynak arşivi → statik denetim → `rpmbuild -bb` → doğrulama |
| `check-spec.sh` | rpmbuild'siz **statik doğrulama + emülasyon** (aşağıda) |
| `epson-tool.rpmlintrc` | rpmlint filtreleri (`non-executable-script` main.py, `no-manual-page-for-binary`) |

Çıktı (dist etiketi dosya adına girmez):

```
packaging/dist/epson-tool-<VERSION>-<RELEASE>.noarch.rpm     (şu an RELEASE = 1)
```

## Kullanım

```sh
./packaging/rpm/build.sh                 # rpmbuild varsa RPM üretir; yoksa statik denetimden sonra 77
./packaging/rpm/check-spec.sh            # yalnızca statik doğrulama (rpmbuild gerekmez)
./packaging/build-all.sh --only rpm
```

`build.sh` adımları:

1. `packaging/common/build-source.sh` → `packaging/dist/epson-tool-<VERSION>.tar.gz` (Source0 ile aynı ad ve kök dizin).
2. `check-spec.sh` (her zaman; başarısızsa çıkış 1).
3. `rpmbuild` yoksa: net mesaj + **çıkış 77**.
4. `packaging/.build/rpm/topdir/{SOURCES,SPECS,...}` hazırlanır (`~/rpmbuild` kullanılmaz) ve
   `SOURCE_DATE_EPOCH=<RELEASE_EPOCH> rpmbuild -bb --define "_topdir …" --define 'dist %{nil}'`
   (`use_source_date_epoch_as_buildtime`, `clamp_mtime_to_source_epoch` ile).
5. Doğrulama: `rpm -qpi`, `--requires/--recommends/--suggests`, NEVRA = dosya adı, dosya listesi + modlar
   (8 dosya + `%dir /usr/share/epson-tool`), yük açılıp (`rpm2cpio | cpio` ya da `bsdtar`) `main.py` = depodaki,
   `usr/bin/epson-tool --version`, `desktop-file-validate`, `appstreamcli validate --no-net`
   (paket içindeki kopyalar), bilgi amaçlı `--selftest`; `rpmlint -r epson-tool.rpmlintrc` (kuruluysa, ölümcül değil).

Kurulum (hedef sistemde): `sudo dnf install ./packaging/dist/epson-tool-<VERSION>-1.noarch.rpm`

## Spec özeti

- `Source0: %{url}/archive/v%{version}/%{name}-%{version}.tar.gz` — GitHub etiket arşivi; yerelde/CI'da aynı adlı
  `build-source.sh` arşivi SOURCES'a konur (ikisinde de kök dizin `epson-tool-<VERSION>/`, içinde `main.py` +
  `packaging/common/`).
- `%prep`: `%autosetup -n %{name}-%{version}` · `%build`: boş · `%install`:
  `DESTDIR=%{buildroot} PREFIX=%{_prefix} sh packaging/common/install.sh`
- `%check`: `desktop-file-validate`, `appstreamcli validate --no-net`, `epson-tool --version` (BUILDROOT içinde).
- `%files`: tam liste (7 dosya + `%dir %{_datadir}/%{name}`) ve `%license packaging/common/LICENSE`
  (`/usr/share/licenses/epson-tool/LICENSE`).
- Bağımlılıklar (`common/DEPENDENCIES.md`; Fedora adları mdapi/rawhide ile doğrulandı):

| Tür | Fedora | openSUSE (`%if 0%{?suse_version}`, **doğrulanmadı**) |
|---|---|---|
| Requires | `python3`, `python3dist(pyqt6)`, `python3dist(pillow)`, `python3dist(pycups)`, `python3-sane`, `hicolor-icon-theme` | aynı (python3dist sağlayıcıları ve `python3-sane` adı d?) |
| Recommends | `sane-backends`, `net-snmp-utils`, `avahi-tools`, `cups-client`, `libcupsfilters` (testprint), `sane-airscan` | `sane-backends`, `net-snmp`, `avahi-utils`, `cups-client`, `cups-filters`, `sane-airscan` |
| Suggests | `cups` | `cups` |
| BuildRequires | `desktop-file-utils`, `/usr/bin/appstreamcli` (Fedora: `appstream`, openSUSE: `AppStream`) | |

`hicolor-icon-theme` DEPENDENCIES.md'de yoktur; `/usr/share/icons/hicolor` dizin sahipliği için Fedora
yönergesi gereği eklendi. `python3-sane` Fedora'da `python3dist(...)` sağlamadığından adıyla yazıldı.

## Statik doğrulama: `check-spec.sh`

rpmbuild/rpmspec/rpmlint olmayan makinede spec'i şu şekilde doğrular (çıkış 0/1):

1. Sözdizimi: her satırda `%{…}`/`%(…)` kapanışı, `%if/%else/%endif` dengesi, bölümlerin tam bir kez
   bulunması, yorumlarda `%%` ile kaçırılmamış makro olmaması.
2. `Name/Version/License/URL/Summary/%description` = `metadata.env`; `BuildArch: noarch`;
   `%global appid` = `APP_ID`; `Release: N%{?dist}`; Source0 dosya adı = build-source arşivi.
3. Zorunlu `Requires` listesi; `%changelog` ilk girdisinin gün adı/tarihi, bakımcısı ve `<Version>-<Release>`'i.
4. **Emülasyon**: arşiv `%autosetup -n` ile açılır, `%install` gövdesi makrolar genişletilerek `sh -e` ile
   geçici BUILDROOT'a çalıştırılır, `%check` gövdesi çalıştırılır; `%files` (genişletilmiş) BUILDROOT ile
   karşılaştırılır — listelenip kurulmamış ("File not found") ya da kurulup listelenmemiş ("Installed (but
   unpackaged) file(s)") dosya yoksa geçer; `%license` dosyası derleme dizininde aranır. Ek olarak `%install`
   çıktısı, `install.sh --prefix=/usr --destdir=…` kanonik çağrısının çıktısıyla (yol + mod) aynı olmalıdır.
   Tanımadığı bir makro kalırsa hata verir (spec'e yeni makro eklenirse betikteki `M` tablosuna ekleyin).

Geçici dizin: `packaging/.build/rpm/check-spec/`.

## CI ön koşulları

- Konteyner: **`fedora`** (ör. `fedora:latest`; openSUSE için `opensuse/tumbleweed`, adlar doğrulanmadı).
- Paketler: `rpm-build desktop-file-utils appstream` + `tar gzip findutils coreutils` (temel imajda) ;
  isteğe bağlı `rpmlint`, `cpio` (yük doğrulaması; yoksa bsdtar → `libarchive`'den `bsdtar`),
  `python3-pyqt6 python3-pillow python3-cups python3-sane` (`--selftest` için; yoksa yalnızca uyarı).
- Kök olarak çalışabilir (rpmbuild kökü reddetmez; topdir depo içindedir).

```sh
dnf install -y rpm-build desktop-file-utils appstream tar gzip cpio rpmlint
CI=true ./packaging/rpm/build.sh
```

## Bilinen sınırlamalar

- Bu makinede `rpmbuild`, `rpm`, `rpmspec`, `rpmlint` yok: RPM **yerelde üretilmedi**; yalnızca
  `check-spec.sh` ile statik doğrulandı. Gerçek üretim ve rpmlint CI'da doğrulanacak.
- openSUSE adları ve `%{suse_version}` dalı doğrulanmadı.
- Man sayfası yok (`no-manual-page-for-binary` filtrelendi).
- Kaynak RPM (`-bs`/SRPM) üretilmez; gerekirse `rpmbuild -bs` ile aynı topdir'de üretilebilir.
