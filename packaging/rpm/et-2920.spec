# et-2920 — Fedora (ve openSUSE) RPM spec dosyası.
#
# Kurulum düzeninin tek kaynağı packaging/common/install.sh'tir; bu spec onu çağırır,
# dosya kopyalama mantığını çoğaltmaz. Name/Version/License/URL/Summary değerleri
# packaging/common/metadata.env ile aynı tutulmalıdır (common/check-consistency.sh ve
# rpm/check-spec.sh denetler).
#
# Yerel/CI derleme: packaging/rpm/build.sh
#   - Source0 olarak packaging/common/build-source.sh çıktısı (aynı dosya adı, aynı kök dizin
#     <name>-<version>/ ve aynı main.py + packaging/common/ yerleşimi) SOURCES'a konur;
#   - rpmbuild --define 'dist %%{nil}' ile dosya adına dist etiketi girmez.
# (Yorumlardaki makrolar rpm tarafından genişletildiği için %% ile kaçırılmıştır.)
# Bağımlılık kararları: packaging/common/DEPENDENCIES.md §2-§3.

%global appid io.github.ilkerbesken.Et2920
# /usr/share/et-2920/main.py için otomatik .pyc derlemesi kapalı (eski Fedora'larda site-packages
# dışı derleme varsayılan açıktı; aksi hâlde __pycache__ "unpackaged file" hatası verir).
%global _python_bytecompile_extra 0
# Eski dağıtımlarda tanımlı değilse
%{!?_metainfodir:%global _metainfodir %{_datadir}/metainfo}

Name:           et-2920
Version:        1.0.1
Release:        1%{?dist}
Summary:        Unofficial desktop control panel for the ET-2920 all-in-one printer

License:        GPL-3.0-or-later
URL:            https://github.com/ilkerbesken/ep2920-tool
# GitHub etiket arşivi (v<sürüm>); kök dizin %%{name}-%%{version}/. Yerel derlemede aynı adlı
# build-source.sh arşivi kullanılır.
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz

BuildArch:      noarch

# %%check için
BuildRequires:  desktop-file-utils
BuildRequires:  /usr/bin/appstreamcli

# Zorunlu (DEPENDENCIES.md "Requires"). Fedora adları mdapi (rawhide) ile doğrulandı:
# python3dist(pyqt6) <- python3-pyqt6-base, python3dist(pillow) <- python3-pillow,
# python3dist(pycups) <- python3-cups, python3-sane (python3dist(...) sağlayıcısı YOK).
Requires:       python3
Requires:       python3dist(pyqt6)
Requires:       python3dist(pillow)
Requires:       python3dist(pycups)
# openSUSE: python3-sane sağlayıcısı DOĞRULANMADI (d?; paket adı python3NN-sane).
Requires:       python3-sane
# /usr/share/icons/hicolor dizin sahipliği (Fedora paketleme yönergesi)
Requires:       hicolor-icon-theme

# Önerilen (DEPENDENCIES.md "Recommends"): scanimage, snmpwalk, avahi-browse, lp, testprint
%if 0%{?suse_version}
# openSUSE adları DOĞRULANMADI (d?; software.opensuse.org erişilemedi, yalnızca Repology).
Recommends:     sane-backends
Recommends:     net-snmp
Recommends:     avahi-utils
Recommends:     cups-client
Recommends:     cups-filters
%else
# Fedora adları mdapi (rawhide) ile doğrulandı; testprint Fedora'da libcupsfilters içinde.
Recommends:     sane-backends
Recommends:     net-snmp-utils
Recommends:     avahi-tools
Recommends:     cups-client
Recommends:     libcupsfilters
%endif
# eSCL/WSD ağ tarayıcı sürücüsü (ET serisi)
Recommends:     sane-airscan
# Yazıcı başka makinedeki CUPS'a bağlı olabilir; yerel sunucu dayatılmaz.
Suggests:       cups

%description
ET-2920 Tool is an unofficial desktop control panel for the ET-2920 all-in-one printer
(print, scan, copy, maintenance). It lets you print documents and images through CUPS,
make copies, scan via SANE (saving to PDF, PNG or JPEG), read ink levels over
SNMP and run maintenance tasks such as nozzle check, print-head cleaning and
alignment.

%prep
%autosetup -n %{name}-%{version}

%build
# Derlenecek bir şey yok: tek dosyalık Python uygulaması (main.py doğrudan çalıştırılır).

%install
DESTDIR=%{buildroot} PREFIX=%{_prefix} sh packaging/common/install.sh

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/%{appid}.desktop
appstreamcli validate --no-net %{buildroot}%{_metainfodir}/%{appid}.metainfo.xml
test "$(%{buildroot}%{_bindir}/%{name} --version)" = "%{name} %{version}"

%files
%license packaging/common/LICENSE
%{_bindir}/%{name}
%dir %{_datadir}/%{name}
%{_datadir}/%{name}/main.py
%{_datadir}/%{name}/VERSION
%{_datadir}/applications/%{appid}.desktop
%{_datadir}/icons/hicolor/scalable/apps/%{appid}.svg
%{_datadir}/icons/hicolor/256x256/apps/%{appid}.png
%{_metainfodir}/%{appid}.metainfo.xml

%changelog
* Mon Nov 30 2026 Ilker Besken <ilkerbesken@gmail.com> - 1.0.1-1
- New light interface, command palette (Ctrl+K), toast notifications, TR/EN language option, dropdown fixes, renamed packages

* Sat Nov 28 2026 Ilker Besken <ilkerbesken@gmail.com> - 1.0.0-1
- First packaged release
