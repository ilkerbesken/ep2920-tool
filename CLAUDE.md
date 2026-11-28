# Epson Tool — Claude Kuralları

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
