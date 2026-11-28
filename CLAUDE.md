# ET-2920 — Claude Kuralları

## Çalışma Yöntemi: Takım Lideri Modu (Kalıcı Kural)

Claude bu projede **yalnızca takım lideri** olarak çalışır. Doğrudan kod yazmaz.

### Lider Görevleri
1. **İncele** — değiştirilecek sınıfları ve satır aralıklarını belirle
2. **Planla** — işi en fazla 4 pakete böl; her paket kendi sınıf kümesine dokunur, dosya çakışması olmaz
3. **Devret** — her paketi ayrı bir oturuma (Opus 5.5 modeli) ata; brief içerir:
   - Görev açıklaması
   - İzin verilen dosya/sınıflar
   - Kabul kriterleri (sözdizimi kontrolü dahil)
4. **Yönet** — oturumlar paralel çalışır; lider bekler ve sonuçları toplar
5. **Birleştir & Doğrula** — sözdizimi kontrolü + uygulamayı başlatıp görsel test

### Paket Kuralları
- Maksimum 4 paket
- Paketler arasında ortak dosya/sınıf yok
- Her oturum yalnızca kendi sınıflarını değiştirir
- Her oturum sözdizimi kontrolü yapıp raporlar

### Brief Şablonu (her oturum için)
```
Görev: [sınıf adları ve satır numaraları]
İzin verilen dosyalar: [yalnızca bu sınıflar]
Kabul kriterleri:
1. python -c "import ast; ast.parse(...)" geçmeli
2. Mevcut işlevsellik korunmalı
3. Uygulamayı başlatma, sadece sözdizimi kontrolü yap
```

## Adlandırma Kuralı: ET-2920 (Kalıcı Kural)

- Uygulama, komut, paket, dosya, artefakt ve kimlik adlarında `epson-tool` ya da `EpsonTool` kullanılmaz;
  bunların yerine `et-2920` / `Et2920` kullanılır.
  - Örnekler: `et-2920`, `et-2920_1.0.0-1_all.deb`, `et-2920-1.0.0-x86_64.AppImage`,
    `et-2920-1.0.0-1.noarch.rpm`, `et-2920-1.0.0-1-any.pkg.tar.zst`,
    `io.github.ilkerbesken.Et2920.flatpak`, `io.github.ilkerbesken.Et2920`.
- Marka adı yalnızca açıklama/hakkında alanlarında (`SUMMARY`, `DESCRIPTION`, metainfo açıklaması,
  GitHub repo açıklaması) ve yalnızca `epson et-2920 cihazlar için kullanılır` biçiminde geçebilir.
  Başka hiçbir yerde kullanılmaz.
- Arayüz metinleri, launcher, masaüstü/metainfo dosyaları, Flatpak manifesti, CI işleri ve çıktı
  dosya adlarında ET-2920 adı kullanılır.
- Bu kural bundan sonraki tüm commit, push ve paket derlemelerinde uygulanır; yayınlanmış v1.0.0
  artefaktları yeniden adlandırılmaz.
