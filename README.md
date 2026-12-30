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

Mobil sürüm 0.7, Android WebView ve iOS WKWebView içinde paketlenen arayüzü kullanır. İnternet isteklerini cihaz yapar. Render gerekmez. Canlı ekran 61 saniyede, maç önü 5 dakikada yenilenir. Yıldızlar cihazda saklanır. Test için node test-mobile.js çalıştırın.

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
- [OpenFootball](https://github.com/openfootball/football.json) yedi Avrupa ligi için sezon verileri. [OpenLigaDB](https://openligadb.de/lizenz) Bundesliga fikstürü, ODbL.
- [Football Mania / LiveScore MCP](https://livescoremcp.com/) ikinci canlı ve program sağlayıcısıdır. Kişisel değerlendirme ortamında PERSONAL_MCP=1 ile etkinleşir. Genel dağıtımda varsayılan kapalıdır.

Depoya kullanıcı kayıtları, maç dökümleri veya gizli anahtarlar dahil edilmemiştir. Render DATABASE_URL ile Neon üzerinde match_archive tablosuna yazar. 
## Mobil analiz günlüğü

Canlı, Maç Önü ve Biten Maçlar sekmeleri aynı maç için başlama zamanı ve sadeleştirilmiş takım adlarıyla eşleştirme yapar. Sağlayıcı ad veya saat değiştirirse eşleşme kaçabilir. Maç önünde ekran çevresindeki kartlar için geçmiş sorgulanır. Kırmızı, sarı, yeşil ve gri sırasıyla yüksek, orta, düşük ve çok az baskı veya yetersiz veridir. Aynı grupta yükseliş önceliklidir. Renk gol ihtimali yüzdesi değildir.

Ayarlar bölümünde NVIDIA anahtarı girildiğinde otomatik AI açıksa cihaz verileri doğrudan NVIDIA'ya yollar. Anahtar mobil cihazın anahtar deposunda tutulur. Yeniden değerlendirme canlıda skor değişince veya son yorumdan beş dakika sonra sıraya girer. Otomatik analizi kapatabilirsiniz. Uygulama kapalıyken analiz toplanmaz. Yıldızlı SportScore maçlarının yerel bildirimleri izin gerektirir ve arka planda gecikebilir.

Mobil cihaz, motor ve NVIDIA yorumlarını, skorları, istatistikleri ve değerlendirmeleri kurulum başına rastgele bir belirteçle /v1/journal üzerinden Neon radar_events tablosuna gönderir. Anahtar ve favori listesi bu isteğe dahil edilmez. Bağlantı kesilince kayıtlar yerel sırada bekler. Uygulama verileri silinirse belirteç de kaybolur. Bu sürümde cihazlar arasında hesap eşleştirme yoktur.

Uygulama açıkken sonuç kontrolü başlangıçtan yaklaşık 15 saniye sonra ve ardından beş dakikada bir bekleyen bir maç gününü tarar. Biten Maçlar sekmesi de seçili günü kontrol eder. Başarı yüzdesi, doğru öngörü sayısının değerlendirilebilir öngörülere oranıdır. Motor ve NVIDIA ayrı sayılır. Maç önünde ilk geçerli 1/X/2 ve tam skor, canlıda skor başına ilk geçerli gol yönü değerlendirilir. İki takım da daha sonra gol atmışsa sıralama için olay kaydı gerekir. Gol beklenirken maç aynı skorla bittiyse tahmin yanlıştır. Geçmişe dönük tahmin üretilmez.
