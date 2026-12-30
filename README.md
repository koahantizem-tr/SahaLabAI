# SahaLabAI

Web servisi, SwiftUI ve Android uygulamaları birbirinden bağımsız çalışır. Ücretli anahtar veya veritabanı bağlantısı gerekmez. Sunucu kapanınca geçici veriler silinir. Tahminler deneyseldir.

## Render ve yerel test

Render Blueprint kökteki `render.yaml` dosyasını okur. Ücretsiz web servisi `backend` dizininde tek işlemle çalışır. Sağlık yolu `/health`, panel yolu `/`. Ücretsiz sunucu uykudan uyanırken ilk açılış gecikebilir.

    cd backend
    python -m pip install -r requirements.txt
    python -m unittest -v
    python -m uvicorn server:app --port 8000

Python 3.12 önerilir. Yerel panel http://127.0.0.1:8000 adresinde açılır.

## Mobil uygulamalar

Mobil sürüm 0.9, Android WebView ve iOS WKWebView içinde paketlenen arayüzü kullanır. İnternet isteklerini cihaz yapar. Render gerekmez. Canlı ekran 61 saniyede, maç önü 5 dakikada yenilenir. Yıldızlar cihazda saklanır. Test için node test-mobile.js çalıştırın.

- Android 8 ve üstü. JDK 17, SDK 35 ve Gradle 8.9 ile `cd android && gradle :app:assembleDebug`.
- iOS 16 ve üstü. macOS'ta `cd ios && xcodegen generate && open SahaLabAI.xcodeproj`. Cihaza kurulum için imzalama gerekir.
- GitHub Actions testleri ve derlemeleri çalıştırır. Başarılı mobil işlerin çıktıları debug APK ve imzasız IPA paketidir.

## Veri sözleşmesi

| Yol | Yanıt |
| --- | --- |
| /feed/live | Canlı maçlar, dakika ve skor, kaynak durumu |
| /feed/today ve /feed/tomorrow | Türkiye saatine göre henüz başlamamış karşılaşmalar |
| /detail/{match_id} | Canlı listedeki detail alanı ile istenen istatistikler |

Liste yanıtında matches, feeds, date, at ve partial bulunur. İstatistik çiftleri ev sahibi ve deplasman sırasındadır. Çelişkili skorun etiketi uyarıya döner, detay açılmaz. Eksik değerler sıfıra çevrilmez. Dakikada en fazla beş yeni detay sorgusu yapılır, sonuçlar 60 saniye paylaşılır. Kapsam ve gecikme sağlayıcıya bağlıdır.

## Model ve sınırlar

OpenFootball ile eşleşen maçlarda iç ve dış sahada en az beşer geçmiş maç varsa son on sonuca kadar kullanılır. Lig ortalaması ile dengelenmiş bağımsız Poisson dağılımları 1/X/2 olasılıklarını ve en olası skoru verir. İY için aynı eşik ayrıca uygulanır. Ev, beraberlik, deplasman sırası sabittir. Veri yetersizse tahmin boş kalır. Mobilde OpenFootball tahmini yoksa SportScore takım geçmişinden en son on bitmiş maç incelenir. En az beşer sonuç gerekir. Canlı baskı endeksi kümülatiftir. Ağırlıklar isabetli şut 4, tehlikeli atak 3, isabetsiz şut ve korner 1,5. İki tarafın sayısına birer eklenerek aşırı değerler yumuşatılır. Sıradaki gol göstergesi doğruluğu ölçülmemiş sezgisel bir sinyaldir.

## Sağlayıcılar

- [Powered by SportScore](https://sportscore.com/) canlı skor, seçili detaylar ve program. [Koşullar](https://sportscore.com/developers/terms/). Görünür kaynak bağlantısını koruyun.
- [OpenFootball](https://github.com/openfootball/football.json) sekiz Avrupa ligi için sezon verileri. [OpenLigaDB](https://openligadb.de/lizenz) Bundesliga fikstürü, ODbL.
- [Football Mania / LiveScore MCP](https://livescoremcp.com/) ikinci canlı ve program sağlayıcısıdır. Kişisel değerlendirme ortamında PERSONAL_MCP=1 ile etkinleşir. Genel dağıtımda varsayılan kapalıdır.

Depoya kullanıcı kayıtları, maç dökümleri veya gizli anahtarlar dahil edilmemiştir. Render DATABASE_URL ile Neon üzerinde match_archive tablosuna yazar. 
## Mobil analiz günlüğü

Canlı, Maç Önü ve Biten Maçlar sekmeleri aynı maç için başlama zamanı ve sadeleştirilmiş takım adlarıyla eşleştirme yapar. Sağlayıcı ad veya saat değiştirirse eşleşme kaçabilir. Maç önünde ekran çevresindeki kartlar için geçmiş sorgulanır. Kırmızı, sarı, yeşil ve gri sırasıyla yüksek, orta, düşük ve çok az baskı veya yetersiz veridir. Aynı grupta yükseliş önceliklidir. Renk gol ihtimali yüzdesi değildir.

Ayarlar bölümünde NVIDIA anahtarı girildiğinde otomatik AI açıksa cihaz verileri doğrudan NVIDIA'ya yollar. Anahtar mobil cihazın anahtar deposunda tutulur. Yeniden değerlendirme canlıda skor değişince veya son yorumdan beş dakika sonra sıraya girer. Otomatik analizi kapatabilirsiniz. Uygulama kapalıyken analiz toplanmaz. Yıldızlı SportScore maçlarının yerel bildirimleri izin gerektirir ve arka planda gecikebilir.

Mobil cihaz, motor ve NVIDIA yorumlarını, skorları, istatistikleri ve değerlendirmeleri kurulum başına rastgele bir belirteçle /v1/journal üzerinden Neon radar_events tablosuna gönderir. Anahtar ve favori listesi bu isteğe dahil edilmez. Bağlantı kesilince kayıtlar yerel sırada bekler. Uygulama verileri silinirse belirteç de kaybolur. Bu sürümde cihazlar arasında hesap eşleştirme yoktur.

Uygulama açıkken sonuç kontrolü başlangıçtan yaklaşık 15 saniye sonra ve ardından beş dakikada bir bekleyen bir maç gününü tarar. Biten Maçlar sekmesi de seçili günü kontrol eder. Başarı yüzdesi, doğru öngörü sayısının değerlendirilebilir öngörülere oranıdır. Motor ve NVIDIA ayrı sayılır. Maç önünde ilk geçerli 1/X/2 ve tam skor, canlıda skor başına ilk geçerli gol yönü değerlendirilir. İki takım da daha sonra gol atmışsa sıralama için olay kaydı gerekir. Gol beklenirken maç aynı skorla bittiyse tahmin yanlıştır. Geçmişe dönük tahmin üretilmez.

## 0.8 karşılaştırma ve değerlendirme

Uygulama açıkken Canlı ekranında yaklaşık 61 saniye arayla alınan ölçümler karşılaştırılır. Aynı skor ve yarıda, 30 saniye ile 150 saniye arası ölçümler kabul edilir. Gol, devre değişimi, eksik veri ve düzeltilen sayaçlar için sinyal bekletilir. Karttaki baskı yüzdesi gol olasılığı değildir. İY ve MS skor senaryosu mevcut skora bir gol ekler. Son beş dakika ve 45+ / 90+ sürelerinde skor senaryosu üretilmez. Yön için tekrarlanan baskı ve isabet gerekir. Devre ve bitiş skorları ayrı ölçülür. Detayda tüm ölçülebilir yorumlar işaretlenir. Özette ilk geçerli tahmin sayılır.

Motor skor farkının işareti, devre ve kritik süreye göre gruplandırılmış son 500 kayıtlı maçtan yararlanır. Aynı grupta 12 sonuçtan sonra yumuşatılmış isabet oranı gol yönü eşiğini sınırlı ölçüde ayarlar. Bu cihazdaki NVIDIA geçmişi de bağlam olarak gönderilir. Model ağırlıkları değişmez. Eşikler deneyseldir.

SportScore tablosunda yalnızca aynı müsabakanın aynı grubunda iki takım da doğrulanırsa sezon istatistikleri kullanılır. SahaLab Elo, OpenFootball liginde önceki ve mevcut sezondan maç öncesinde bitmiş sonuçlarla hesaplanır. Başlangıç 1500, güncelleme katsayısı 20, ev avantajı 55, en az beş maç gerekir. Tablo ve Elo etkisinin toplamı log gol oranında ±0,22 ile sınırlıdır.

## Oran geçmişi

Render, Football-Data.co.uk kaynağındaki sekiz birinci lig için üç sezonun ilk piyasa ortalamasını ve mevcut kapanış ortalamasını Neon üzerinde saklar. İlk değer kesin açılış anı değildir. Mobil uygulama /v1/market/YYYY-MM-DD ile İngiltere tarihine göre özet alır. Tarih, takım çifti ve ev/deplasman sırası eşleşmelidir. Aynı ligde son 1095 gün içinde, maç gününden önce biten karşılaşmalarda üç 1/X/2 değerinin her biri için ±0,50 uygulanır. İY → MS yüzdeleri yalnızca iki skoru da bilinen maçlardan hesaplanır. Kapanış karşılaştırması yalnızca biten maçta yapılır. Dağılım bilgi amaçlıdır. Veri sağlayıcısının ticari yeniden kullanım koşulları dağıtımdan önce ayrıca doğrulanmalıdır.

## 0.9 canlı maç sıralaması

Son ölçüm aralığı ile yaklaşık 3, 5 ve 10 dakikalık değişimlerin dakika başına hızları sırasıyla %50, %28, %15 ve %7 ağırlık alır. Yalnızca aynı skor ve devrede kesintisiz ölçülen aralıklar kullanılır. Eksik pencereler çıkarılır ve ağırlıklar yeniden ölçeklenir. Gerçek süre ve değişimler detay ekranındadır. Kırmızı için son aralıkta isabet, yüksek tempo, yön üstünlüğü ve o takım için gol sinyali gerekir. Kritik sürede son üç dakikada aynı tarafın iki isabeti aranır. Devre arasında tahmin durur. Renkler deneysel sinyallerdir, gol olasılığı yüzdesi vermez.

## 0.10 erişim ve ölçüm geçmişi

Sunucu şemasında backend/access.sql gerekir. Tek yönetici anahtarı ilk etkinleştirildiği kuruluma bağlanır. İlk kod ve anahtarlar depoda tutulmaz. Sunucuda kodun özeti kayıtlıdır. Kodlar kaybolduğunda aynısı tekrar gösterilmez. Yönetici ayarlarından süre değiştirildiğinde etkin üyeliğin süresi o andan başlar. Yeni kod işlemi eski cihazı çıkarır ve sonraki etkinleştirmede süre başlar. İptal ile anahtar geçersiz olur. Mobil istemci açılış, geri dönüş ve iki dakika arayla doğrulama ister. Telefon veya imza değişimi yönetici için veritabanında ayrı kurtarma gerektirebilir.

Özel arşiv ve geçmiş oran uçları artık yalnızca yetkisi doğrulanmış yöneticiye POST /v1/journal üzerinden sunulur. Normal kullanıcıların ölçümleri cihazda kalır. Yönetici için uygulama son 14 motor kaydını yerel geçmişle birleştirir. Son ölçüm ile güncel ölçüm arasında 150 saniyeden fazla varsa aradaki net fark saklanır, kısa dönem baskısı için yeni ölçüm beklenir. Uygulama kapalıyken ara istatistik üretilmez.
