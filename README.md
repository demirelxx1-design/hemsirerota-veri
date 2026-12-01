# HemşireRota — kamuya açık veri deposu
Bu paket uygulama kaynak kodu veya kişisel veriler içermez. Actions sekmesinde HemşireRota public data update iş akışını Run workflow ile ilk kez çalıştır. Repo ayarlarında Actions için yazma izni ve iş akışının etkin olması gerekir. Varsayılan olarak UTC 00:23, 06:23, 12:23, 18:23'te çalışır; GitHub geciktirebilir. Public depoda 60 gün depo etkinliği olmazsa zamanlanmış çalışma otomatik kapatılabilir.

Android uygulamasında Profil → Veri durumu → GitHub veri güncellemesi alanına demirelxx1-design/hemsirerota-veri yaz. Kontrol işlemi yeni doğrulanmış JSON'u yerel önbelleğe indirir; açılışta veya Yenile ile okur. Cihazın kaynak takip servisi etkinse yaklaşık altı saatlik kontroller de indirir. Android cihaz testi henüz yapılmadı. Kişisel bilgiler gönderilmez; uygulama kodunu, anketi, geçmiş raporları veya tercih yedeğini bu depoya koyma.

- public/feed.json: yalnızca yeni dönem resmî ÖSYM tablosu kayıtları ve TÜİK ulusal TÜFE. İlk 11.975 kayıt uygulama paketinde kalır.
- public/status.json: kaynakların erişim/değişiklik durumu ve inceleme hataları.
- update.py: kamu kaynaklarını izler, ÖSYM'nin Sağlık Bakanlığı sonuç PDF bağlantılarını arar; her iki öğrenim düzeyinin tam okunması ve satır/kontenjan kontrolleri gerekir. Yeni format, puansız kadro, ulaşılamayan belge, farklı dönem gibi durumlarda yeni dönem yayımlanmaz. AtamaRehberi karşılaştırması ve geçmiş kimlik doğrulaması otomatik değil. Yeni kurumlar eski kurumla kesin ad eşleşmesi yoksa ayrı ID alır; geçmiş sıra referansı kendiliğinden üretilmez.
- TÜİK aylık ulusal TÜFE yalnızca resmî bültenden tam başlık ve iki oran okunursa yenilenir. Bölgesel fiyat, kira, HEP-SEN, Endeksa ve BETAM sayısal verileri için otomatik ayrıştırıcı doğrulanmış değil; kaynak değişimi işaretlenir. Ulusal TÜFE kira tutarı değildir.

Yerel test: python3 -m unittest -v test_update.py. PDF ayrıştırma için poppler-utils gerekir. Üçüncü taraf sitelerden yalnızca izinli açık erişim; engeller aşılmaz.
