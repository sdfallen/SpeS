# SpeS arayüzü · Kâğıt

18 Aralık 2026. Yörünge arayüzünün (PR #80) yerini alır.

## Neden

Kullanıcı Yörünge'yi şöyle değerlendirdi: "çok karışık, çok baştan salma, sanat tasarımı yok"; eski arayüz bundan daha iyiydi. İstek: kullanması basit, karmaşıklıktan uzak, kendine ait bir sanat yönü olan bir arayüz.

Karışıklığın kaynakları:

- Açılışta işin kendisi yerine fizikli bir ekip sahnesi çıkıyordu.
- 22 ekran tek menüde eşit ağırlıkla duruyordu.
- Her bilgi birbirine benzeyen kart ve etiketlerle anlatılıyordu.

## Kullanıcının kararları

- **Düzen** (taslakta gösterildi, itiraz edilmedi): Solda konuşmalar, ortada tek okuma sütunu, altta tek yazma kutusu. Ekip üst çubukta küçük bir rozet; ip fiziği ana ekranda yok.
- **Sanat yönü:** "A · Kâğıt ve mürekkep".
  - Sıcak kâğıt zemin, mürekkep rengi yazı, tek kiremit vurgu.
  - Başlıklarda Windows'un serif yazı tipi Sitka, arayüz yazısında Segoe UI Variable.

## Hedefler

- **İki yüzey:** Konuşma (ana) ve Ayarlar. Başka sayfa yok.
- **Tek birincil eylem:** Her an tek bir birincil eylem var (gönder ya da karar ver). İkincil eylemler sessiz durur.
- **Durumların yeri:** İş ve izin durumu konuşmanın içinde görünür. Başka bir konuşmayı bekleten bir şey üst çubuktaki bildirim işaretinde görünür.
- **Hareket:** Hareket yalnız neden-sonuç anlatır: kısa geçiş ve basınca geri bildirim. Fizik ve sürekli animasyon yok.

## Hedef olmayanlar (anti-hedefler)

- Ekranı dolduran dekor, parlama, yoğun gölge, büyük harfli etiket yığını.
- Aynı işi gören birden fazla giriş yolu. Örneğin iş başlatmanın ayrı bir ekranı olmaz.
- Motor kurallarını gevşetmek. Aşağıdaki "Değişmeyen kurallar" aynen kalır.

## Yüzeyler

### Konuşma (ana)

**Kenar çubuğu:**

- SpeS logosu.
- "Yeni" düğmesi.
- "Sohbet / İş" seçimi.
- Konuşma listesi: Bugün, Bu hafta, Daha eski.
- Altta Ara (Ctrl+K) ve Ayarlar.

**Üst çubuk:**

- Konuşma başlığı.
- **Bildirim işareti:** Bekleyen bir şey yoksa görünmez. Sayıyla görünür; açılınca listeler:
  - masaüstü izni,
  - yazıcı kilidi,
  - karar bekleyen iş,
  - güvenlik uyarısı.
- **Ekip rozeti:** Üç ajanın baş harfi ve durumu. Tıklanınca açılan küçük panelde ayırma, geri katma, lider seçme ve Ayarlar › Ekip bağlantısı var.
- **Durdur:** Her zaman görünür ve her zaman tıklanabilir. Bir şey çalışırken kırmızıdır.

**Okuma sütunu** (en çok 720 px):

- Mesajlar. Kullanıcınınki sağda, ajanınki solda adıyla.
- SpeS'in iş içi talimatları tek satıra katlanır.
- Güvenlik uyarısının eylemleri ve "Yine de kur" mesajın kendi kartındadır.

**İş kartı:** Konuşmanın işi varsa yazma kutusunun hemen üstünde durur ve katlanabilir.

- Hedef, durum ve "x / y doğrulandı" sayacı.
- Adımlar: sorumlu ve kanıt. Yeşil yalnız SpeS testiyle.
- Duraklat, sürdür ve durdur.

**İzin kartı:** Bu konuşmanın bekleyen isteği.

- "Bir kez izin ver" ve "Reddet".
- Süresi dolmuşsa yalnız "Yeniden hazırla".

**Yazma kutusu:**

- Metin alanı, Kime, Dosya ve Gönder.
- **Sohbet alanında:** Gönderim her zaman salt okumadır ve iş yönlendirmesi (`coordination_route`) çağrılmaz.
- **İş alanında:** Kutuda "Yetki" seçimi de bulunur. Gönderim `coordination_route` ve ardından seçili izinle `chat_send` yapar. Proje yazma ya da tam yetki her seferinde ayrı onay ister.
- "Yeni" düğmesi, İş alanında yeni bir iş konuşması açar.

**Boş durum:** Logo, "Ne yapalım?" ve üç kısa öneri.

### Ayarlar (ikinci yüzey)

Aynı pencerede açılır. Solda başlıklı bölüm listesi, sağda içerik, "‹ Konuşmaya dön" ve Esc ile çıkış.

| Başlık | Bölümler |
|---|---|
| Ekip | Ekip ve modeller · Limitler · İş defteri |
| Hesaplar | Bağlantılar · Ücretsiz sohbet · Kurulum |
| Çalışma | Projeler · Önizleme |
| Araçlar | Masaüstü · Tanılama · Onarım · Ses · Telefon |
| Güvenlik | Erişim ve izleyici · Hafıza · Beceriler · İstekler |
| Uygulama | Görünüm · Ortam sağlığı · Hakkında |

Bölümlerin içeriği Yörünge'deki ekranların davranışını aynen taşır. Görünüm sadeleştirildi (kullanıcı kararı, 18 Ara: "sadeleştir"):

- **Tek sütun, ayar listesi:** Yan yana kutu yok. Her bölüm başlığın altında tek satırlık açıklamayla başlar; içerik başlıklı gruplarda satır satır listelenir. Her satırda ad, kısa açıklama ve sağda tek kontrol (anahtar, düğme ya da durum etiketi) bulunur.
- **Durum satırı yalnız gerektiğinde:** Yükleniyor, hata, izin bekliyor gibi durumlar görünür; "boş" durumu ayrıca yazılmaz.
- **Seyrek seçenekler katlanır:** Tek ajana doğrudan görev, klasik asistan, onarım test planı, köprü ve olay araçları, seçili projeyi kaldırma "Gelişmiş" katının içindedir.
- **Ayrıntı panelde:** Model seçimi, iş ayrıntısı ve iş denetimleri, API anahtarı girişi satırdaki düğmeyle ortada açılan panelde yapılır.

## Sanat yönü

**Renk ve yazı:**

| Değişken | Açık (varsayılan) | Koyu eş |
|---|---|---|
| Zemin | #f6f1e7 | #1a1815 |
| Kenar çubuğu | #efe8da | #151310 |
| Yüzey | #fbf8f1 | #221f1a |
| Mürekkep | #1d1a16 | #efe7d9 |
| Soluk metin | #6b6357 | #a99f8f |
| Çizgi | #ddd3c2 | #353028 |
| Vurgu (kiremit) | #b4532a | #e08a5f |
| Başarı | #3d6b4a | #8fc49f |
| Uyarı | #8a5a12 | #e2b25c |
| Tehlike | #a8321f | #f08a7a |

- **Yazı tipleri:** Başlıklar "Sitka Display" ya da "Sitka Text", yoksa Georgia. Arayüz yazısı "Segoe UI Variable Text", yoksa "Segoe UI". Hepsi Windows'un kendi yazı tipi; dışarıdan yazı tipi yüklenmez.
- **Ölçüler:** Gövde yazısı 15 px ve satır yüksekliği 1,55. Köşe yarıçapı 10 px, kartlarda 12 px. Boşluklar 4'ün katı.
- **Logo:** İki elips. Halka kiremit, merkez mürekkep rengi.
- **Uygulama simgesi:** Kâğıt zemin üstünde kiremit halka, mürekkep merkez. Görev çubuğunun açık ve koyu temasında okunur.
- **Hareket:** Geçişler 120–180 ms, yalnız saydamlık ve konum. Hareket azaltma tercihi açıksa geçiş yok.

## Değişmeyen kurallar (motor ve güvenlik)

- **Köprü adaptörü korunur:**
  - Çağrı sonucu normalize edilir.
  - Her yazma isteği tek istek kimliği taşır.
  - Kayıp yanıtta ve Durdur'dan sonraki geç yanıtta istek yeniden gönderilmez; ekran durumu yeniden okur.
- **Durdur** model çağırmaz. Masaüstü görevinin durdurma kimliğini her seferinde yeniden okur.
- **Metin ve gizlilik:**
  - Dinamik metin yalnız `textContent` ile yazılır.
  - Telefon anahtarı ve eşleştirme kodu ekrana yazılmaz.
  - Anahtar kutuları parola alanıdır ve gönderilir gönderilmez boşaltılır.
- **Doğrulama ve onay:**
  - Yeşil "doğrulandı" yalnız SpeS testiyle gösterilir.
  - Onay yalnız bekleyen isteğin kimliği ve sürümüyle verilir; süresi dolan istek onay sayılmaz.
  - Ekipten ayırma, lider ya da yazmakta olan ajan için onay ister.
- **Doküman:**
  - İçerik güvenlik politikası korunur.
  - Uzak kaynak yüklenmez.
  - Tek betik bloğu kullanılır.
- **Köprü kapsamı:** Eski arayüzün kullandığı köprü çağrılarının her birinin yeni bir sahibi olur; bunu bir test denetler.

## Benim kararlarım (kullanıcı kontrol edebilir)

- **Görünüm tercihi:** Yeni bir anahtar `appearance` kullanılır: `light`, `dark` ya da `system`, varsayılan `system` (kullanıcı kararı, 18 Ara: "Windows'a uysun"). Eski `theme` anahtarı yeni arayüzde okunmaz. Bu bilgisayarda kayıtlı "dark" tercihi Kâğıt'ın koyu eşini açtırmasın diye böyle; kullanıcı istediğinde Ayarlar › Görünüm'den koyuya geçer.
- **Masaüstü camı:** 18 Ara'da Kâğıt opaktı. 19 Ara (kullanıcı: "Çok düz ya", "Cam efekti olabilir aslında"): Windows camı kabul edince zemin (%80) ve kenar çubuğu (%72) hafif saydamlaşır, masaüstü belli belirsiz görünür; kartlar, balonlar, yazı alanları ve dar pencerede açılan kenar çubuğu opak kalır. Camın tonu `appearance` tercihini izler (eski `theme` değil). Windows'ta saydamlık efektleri kapalıysa ya da saydamlığı azalt tercihi açıksa zemin dolu kalır. Windows 10'daki boş pencere hatası (#66) ayrıca açık kalır.
- **Kodun yeri:** `ui/yorunge` paketinin adı `ui/app` olur. Yörünge fiziği (`js_orbit`), iş ağacı görünümü ve Yeni iş ekranı silinir. Saf modeller (`treeModel`, `startWork` ve diğerleri) ve testleri kalır.

## Doğrulama

- **Testler:** Tam test takımı, Python sözdizimi ve arayüz betiği kontrolü.
- **Tarayıcı:** Konuşma ve Ayarlar 1366 ve 390 piksel genişlikte, açık ve koyu temada.
- **Gerçek pencere:** Ayrı veri klasörüyle açılır ve ekran görüntüsü kullanıcıya gönderilir. Ayarlar bölümlerinin taşınmasından önce kullanıcının tepkisi beklenir.
