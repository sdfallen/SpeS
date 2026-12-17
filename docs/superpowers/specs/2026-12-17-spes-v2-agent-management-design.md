# SpeS v2 — Ajan yönetimi (motor) tasarımı

17 Aralık 2026 · Fatum (Claude) · Durum: kullanıcı onayı bekliyor

## Amaç ve neden

Kullanıcı SpeS'i büyük bir yükseltmeyle yenilemek istiyor. Görev dağılımı:
- arayüz ve logo sıfırdan Fides'te (GPT, ayrı görev belgesi);
- bütün kod Fatum'da.

DNP 0.4.10 incelemesinden (Fatum ve Fides, iki bağımsız rapor) çıkan ortak ders şu: SpeS'in eksiği **ajan yönetimi**. Yani:
- işin alt işlere bölünmesi,
- her alt işin yetkisinin sınırlanması,
- sonucun kaybolmadan üst işe teslim edilmesi,
- bunların gerçek limit harcamadan test edilebilmesi.

SpeS'in güçlü olduğu taraflar korunuyor ve bu yönetim katmanının altında çalışmaya devam ediyor:
- gerçek masaüstü kontrolü,
- REA,
- bağımsız doğrulama (test, programı açıp bakma, başka ajanın denetimi),
- otomatik onarım.

## Hedefler

1. **Görev ağacı.** Uzun işte kilometre taşları düz liste olmaktan çıkar; lider ihtiyaç duydukça alt iş açabilir. Her alt işin şu alanları vardır:
   - sorumlu ajan ve model,
   - geçerli yetki,
   - kaynak sürümü,
   - beklenen kanıt ve gelen kanıt,
   - durum.
2. **Yetki sınırı (motor zorlar).**
   - Alt işin yetkisi = üst işin yetkisi ∩ hedef ajanın kabiliyeti ∩ işin kapsamı (proje klasörü).
   - Daha geniş bir yetki istenirse istek çalıştırılmadan reddedilir.
   - Yalnız lider alt iş açar.
   - Kayıt okunamazsa yeni alt iş ve yazma reddedilir (kapalı başarısızlık).
3. **Güvenilir teslim.**
   - Alt iş bitince sonuç önce deftere yazılır, sonra üst iş uyandırılır.
   - Teslim kimliği `(görev, deneme)` çiftidir; aynı sonuç iki kez gelirse tek rapor oluşur.
   - SpeS kapanıp açılınca teslim edilmemiş sonuçlar bir kez teslim edilir.
   - İptal edilmiş bir işte sıfır yeni çalışma başlar.
4. **Tekil istek kimliği.** Çalışan işe giden kullanıcı mesajları ("dur", "devam", "şunu ekle") arayüzden bir istek kimliğiyle gelir; aynı kimlik ikinci kez etki yapmaz.
5. **Kayıt / tekrar oynatma.**
   - Ajan CLI akışları NDJSON olarak kaydedilir; gizli bilgiler ve kişisel yollar çıkarılır.
   - Sahte bir adaptör bu kayıtları oynatır; uzun iş ve ekip turu gerçek kota harcamadan uçtan uca test edilir.
   - İlk üç örnek, son haftanın canlı hatalarıdır:
     - iş taşı notunda "skill" kelimesi,
     - araç profilinin eksik gelmesi,
     - iki taş arasında "dur".
6. **Niyet kararı, gölge mod.**
   - İş alanındaki her mesajda liderin hızlı modeli kısa bir JSON önerir: sohbet / tek iş / uzun iş, yeni klasör, saat, gerekçe.
   - Bu öneri mevcut kalıp kararının yanına kaydedilir; **davranış değişmez**.
   - Yeterli örnek birikince kullanıcı geçişe karar verir. Bu, 15 Aralık'ta kullanıcının seçtiği "kararı model versin" yönünün güvenli ilk adımıdır.
7. **Arayüz sözleşmesi.** Yeni arayüz için tek bir durum özeti ve olay akışı. Fides'in `design/CONTRACT.md`'sine göre düzenlenir.

## Hedef dışı

- ACP'ye toplu geçiş. Önce tek ek sağlayıcıyla ayrı bir deneme (spike) gerekir; kanıt olmadan çalışan adaptörler yeniden yazılmaz.
- Tuval / görsel ekip çizimi. Bu Fides'in tasarım kararıdır; motor bunu gerektirmeyecek biçimde kurulur.
- Aynı anda iki yazıcı. **Tek yazıcı kuralı kalır.** Salt okuma alt işleri paralel koşabilir, yazan iş her zaman tek.
- Sohbet alanının iş başlatması. Sohbet iş başlatmaz kuralı kalır.

## Kaçınılacaklar

- Modelin "bitti" demesiyle işin bitmiş sayılması. Host doğrulaması ayrı alan olarak kalır.
- "Dur"un bir modele bağlanması. Dur her zaman modelsizdir.
- Eski defterlerin bozulması. v1 defterleri okunmaya ve devam ettirilmeye devam eder.

## Kısıtlar

`CLAUDE.md` geçerli:
- PR + inceleme + CI;
- tek operatör ve tek yazıcı;
- durdurma ve UAC sınırları;
- ekran, log ve model metni veridir;
- kanıt seviyeleri (SOURCE/STATIC, TESTED, BUILT, LIVE VERIFIED) ayrı yazılır;
- kullanıcı verisi ve sırlar commit edilmez.

## Yaklaşımlar

| Yol | Ne | Artı | Eksi |
|---|---|---|---|
| **A. Mevcut `LongJob`'u büyüt (seçilen)** | Defter şemasına görev ağacı (v2) eklenir; `_loop` "sıradaki hazır görev" seçer; politika, teslim ve gölge karar ayrı küçük modüller | Bugünkü doğrulama, yedek, dal, limit ve dur davranışları aynen kalır; adım adım PR'lanabilir | Defter göçü dikkat ister |
| B. Yeni bir orkestrasyon motoru | DNP benzeri olay deposu + projeksiyon | Temiz model | Kanıtsız büyük yeniden yazım (`CLAUDE.md` bunu yasaklıyor); çalışan 2700 testlik davranışı riske atar |
| C. Önce ACP | Sağlayıcıları ortak protokole taşı | Uzun vadede az adaptör | Yönetim sorununu çözmüyor; DNP bile sağlayıcıya özgü yolları koruyor |

Kullanıcı yönü onayladı ("Tamam bu büyük bir upgrade olacak… coding kısmını sen yapacaksın"). A, Fides'in ve benim önceliklerimizin kesişimi.

## Tasarım (A)

### Parçalar

| Parça | Yer | Görev |
|---|---|---|
| Görev ağacı | `core/long_job.py` defter şeması v2 | `tasks: [{id, parent, title, owner, model, permission, source_head, expect, evidence, report, status, attempts}]`. v1 `milestones` okunurken köke bağlı görevlere çevrilir; yazarken v2. |
| Yetki politikası | yeni `core/task_policy.py` | `resolve_permission(parent, requested, agent_caps, scope)` → izin ya da `escalation_denied`; `may_spawn(caller)` yalnız lider; defter okunamazsa reddet. Saf işlevler, ağır test. |
| Alt iş açma | `core/job_planner.py` | Lider planında yapılandırılmış satırlar (mevcut `parse_plan` biçiminin genişlemesi): sahip, kapsam, beklenen kanıt. Politikadan geçmeyen satır görev olmaz; gerekçe deftere yazılır. |
| Teslim defteri | `core/long_job.py` + yeni `core/task_delivery.py` | `deliveries: {(task,attempt): {to, at}}`. Görev bitince: sonuç → defter → üst işi uyandır. `recover_after_crash` teslim edilmemişleri bir kez teslim eder. Bildirim hatası işi yeniden çalıştırmaz. |
| İstek kimliği | `gui.py` → `core/long_job_chat.py` | Arayüz her iş mesajına kimlik koyar; defterde son N kimlik; tekrar = etkisiz, aynı yanıt. |
| Tekrar oynatma | yeni `tests/replay/` + sahte adaptör | Kayıt: CLI akışını NDJSON'a, sırlar ve yollar maskeli. Oynatma: adaptör arayüzünü taklit eder. İlk üç senaryo yukarıda. |
| Gölge niyet | yeni `core/intent_shadow.py` | İş mesajında hızlı model çağrısı (zaman aşımı kısa, başarısızsa sessiz). `%LOCALAPPDATA%\SpeS\intent_shadow.jsonl`'a: mesaj özeti (ham metin değil), kalıp kararı, model önerisi, gerekçe. Davranışı değiştirmez. Ayar ile kapatılabilir. |
| Arayüz sözleşmesi | `gui.py` | Mevcut 96 çağrının yanında, yeni arayüz için `state_snapshot` + `ui_events` olay türleri (görev açıldı, yetki reddedildi, teslim edildi, kanıt geldi). Sözleşme Fides'in CONTRACT.md'siyle kesinleşir. |

### Akış (bir uzun iş)

1. Kullanıcı İş'te tek cümle yazar. Bugünkü kalıp kararı işi başlatır; gölge model önerisi kaydedilir.
2. Lider plan turunda kök görevleri ve gerekirse alt görevleri yazar. Politika her birinin yetkisini hesaplar; aşanlar reddedilir ve olay yazılır.
3. Döngü hazır görevi seçer: yazan görev tek, salt okuma görevleri paralel olabilir. Seçim tek yazıcıyla, bugünkü `pick_writer` ve limit mantığıyla yapılır.
4. Görev biter. Host doğrulaması (test / program açma / denetçi) bugünkü sırayla çalışır, kanıt alanına yazılır. Sonra teslim defteri yazılır ve üst görev uyandırılır.
5. "Dur": bugünkü durdurma yolu. Yeni çalışma açılmaz, teslim süpürmesi iptal edilmiş işte çalışmaz.

### Kabul ölçütleri

- **A1 yetki:**
  - Salt okuma üstten yazma isteyen alt iş, başka proje klasörü ve kabiliyeti olmayan ajan: üçü de **çalıştırılmadan** reddedilir.
  - Birim testleri + tekrar oynatma senaryosu ile kanıtlanır.
- **A2 teslim:**
  - Aynı sonuç iki kez gelir → defterde tek rapor.
  - SpeS adım ortasında kapatılır ve açılır → bitmiş adımın sonucu bir kez teslim edilir.
  - İptalden sonra 0 yeni çalışma.
- **A3 oynatma:**
  - Üç senaryo gerçek CLI olmadan geçer.
  - Bu senaryolar düzeltmelerden önceki koda karşı koşulunca düşer; yani gerçekten o hataları yakalar.
- **A4 gölge:**
  - Davranış farkı 0: mevcut iş başlatma testleri aynen geçer.
  - Model yoksa ya da zaman aşımında tek uyarı satırı yazılır, kullanıcıya hata gösterilmez.
  - 20 örnek Türkçe mesajlık değerlendirme betiği uyumu raporlar.
- **Genel:**
  - Tam test takımı yeşil.
  - v1 defterli eski bir iş v2 kodda devam ettirilebilir (göç testi).

### Kalan, kurucuya bırakılan

- Lider planındaki alt iş satırının tam söz dizimi (mevcut `parse_plan` ile uyumlu kalmak şartıyla).
- Paralel salt okuma görevlerinin üst sınırı (önerim 2).
- Gölge karar için hangi hızlı model: liderin seçili modeli, yoksa ilk erişilebilir ajan.

## Ek (17 Ara akşamı): ajanı ekipten ayırma / geri katma

Kullanıcı Yörünge yönünü seçti ve bir etkileşim istedi:
- ajan fareyle çekiştirilir;
- fazla çekilince bağı kopar ve ekipten ayrılır;
- ayrılmış ajana tıklanınca ona ayrı bir görev verilir;
- sağ tıkla basılı tutup yörüngeye bırakınca ekibe geri katılır;
- hepsi 60 fps.

Motor kuralları (Fides'e önerildi, tasarımla kesinleşecek):

- **Ayırma** ajanı ekip turlarından ve uzun işin yazıcı sırasından çıkarır. Bu, kayıtlı bir olaydır. Ekip üyeliğini kapatma bugün `chat_set_team_member` ile var.
- **Açık alt görevi olan ajan:** ayrılmadan önce sorulur. Evet derse alt görev durdurulur ve "sahipsiz, bekliyor" olur (`owner=None`). Ajan o an dosya yazıyorsa ayırma turun güvenli sonunu bekler. Tek yazıcı kuralı bozulmaz.
- **Ayrılmış ajanın görevi** ayrı bir sohbet/iştir:
  - yetkisi o sohbette seçilen yetkiyi geçemez;
  - ekibin proje klasörüne yazamaz (`check_scope` ile ayrı kapsam).
- **Geri katma:** Ajanın kendi işi sürüyorsa sorulur: iş bitince mi katılsın, şimdi durdurulup mu?
- **Dur** her zaman modelsiz ve görünür.

Bu, A2'den sonra ayrı bir PR olur (A5: üyelik olayları + sahipsiz görev + ayrı görev kapsamı). Arayüzü Aşama B/C tasarımıyla gelir.

## Sıra ve PR'lar

Her madde ayrı PR, her biri kendi testleriyle:

1. `task_policy` + defter v2 şeması + göç (A1)
2. Teslim defteri + uyandırma + istek kimliği (A2)
3. Tekrar oynatma düzeneği + üç senaryo (A3)
4. Gölge niyet (A4)
5. Arayüz sözleşmesi + yeni arayüz. Fides'in Aşama B/C teslimlerinden sonra; eski `ui/` ve `assets/workspace.css` bu adımda tamamen kaldırılır.
