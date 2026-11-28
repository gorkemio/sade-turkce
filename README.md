# sade-turkce

Resmî Türkçe metinleri sade Türkçeye çevirme ve bu sırada anlamın korunup korunmadığını ölçme denemesi. Türkiye'de barındırılan EVREN platformunda bir üretici model (glm-5.3) 30 resmî paragrafı sadeleştirdi; okunabilirlik Ateşman puanıyla, anlam korunumu bir karar modeliyle (Clef) ölçüldü. Planlanan insan denetimi yapılmadı; yerine yapay zekâ asistanının okuması var.

**Durum:** erken pilot. Sonuçlar 30 kısa metne ve tek çalıştırmaya dayanıyor; anlamın korunup korunmadığını bir insan denetlemedi. Sade sürümler bir dil modelinin çıktısıdır; hukuki bilgi kaynağı değildir.

## Kısaca

Sorulan soru şuydu: bir dil modeli resmî bir paragrafı sadeleştirirken bilgiyi koruyor mu, ve bunu her seferinde bir insana okutmadan bir karar modeline sorarak denetlemek mümkün mü?

| Ölçüm | Sonuç |
|---|---|
| Ateşman puanı, ortanca (yüksek puan kolay metin demektir) | 19,3 → 46,4; 30 metnin 30'unda yükseldi |
| "Çok zor" düzeyindeki metin sayısı | 22 → 5; hiçbir metin "kolay" düzeyine çıkmadı |
| Clef'e göre sade metinde korunan bilgi maddesi | 137 / 139 |
| Clef'e göre sade metne eklenmiş bilgi maddesi | 1 / 135 |
| Yapay zekâ asistanının okumasına göre anlam korunmuş mu (insan denetimi değil) | evet 25, kısmen 5, hayır 0 |
| Clef'in ve asistanın sorunlu bulduğu metin çiftlerinin kesişimi | 0 (Clef 3 çift, asistan 5 çift) |

- **Metinler daha okunur oldu ama "kolay" olmadı.** Kazanç cümlelerin bölünmesinden geliyor; hukuk ve ekonomi terimleri yerinde kaldığı için puanlar "orta güçlükte" düzeyinde duruyor.
- **Clef neredeyse her şeyi "korunmuş" saydı.** İşaretlediği üç çiftin üçünü de asistan sorunsuz buldu; asistanın işaretlediği beş çiftin hiçbirini Clef işaretlemedi.
- **İnsan denetimi yapılmadı.** 30 metin çiftini (özgün ve sade) bir insan değil, projeyi birlikte geliştiren yapay zekâ asistanı değerlendirdi. Buradaki karşılaştırma iki yapay zekâ arasındadır; hangisinin haklı olduğunu göstermez. "Karar modeli insan okumasının yerini tutar mı" sorusu bu yüzden yanıtsız kaldı.

Tam tablo ve sınırlar aşağıda, [Sonuçlar](#sonuçlar) bölümünde.

## Neden bu proje

Kanunlar, tebliğler ve kurum duyuruları insanların haklarını, sürelerini ve yükümlülüklerini anlatır; ama uzun cümleler ve hukuk diliyle yazıldıkları için okunmaları zordur. Dil modelleri bu metinleri kolayca "sadeleştirir". Asıl soru sadeleştirmenin bedelidir: on dört günlük bir süre, bir istisna ya da "kimin ne yapacağı" yol üstünde kaybolursa sade metin yanlış bilgi verir.

Bu proje iki şeyi ölçmeye çalışıyor:

- Sadeleştirme metni gerçekten daha okunur yapıyor mu, yaparken bilgiyi koruyor mu?
- Bilginin korunup korunmadığını her seferinde bir insana okutmadan, bir karar modeline sorarak ölçmek mümkün mü; modelin kararı insanınkiyle ne kadar örtüşüyor?

## Neler kullanıldı

| Bileşen | Ne için |
|---|---|
| [EVREN](https://evren.ssyz.org.tr/llm-inference) LLM API'si | Açık ağırlıklı modelleri yurt içindeki altyapıda çalıştıran platform; OpenAI uyumlu sohbet ucu (`/v1/chat/completions`) ve tipli karar ucu (`/v1/systemone`) kullanıldı |
| glm-5.3 (`zai/glm-5.3-fp8`) | Platformun en yetenekli üretici modeli (753 milyar parametre, uzmanlar karışımı); sadeleştirme ve bilgi maddesi çıkarma |
| Clef (`Cloudflare/clef`) | Karar modeli (27 milyar parametre); metin üretmez, sorulan her evet/hayır sorusuna olasılık döndürür |
| Ateşman okunabilirlik formülü | Türkçe için cümle ve sözcük uzunluğuna dayalı okunabilirlik puanı (1997) |
| Python 3.9 standart kütüphanesi | İstemci, paralel gönderim, ölçüm ve işaretleme aracı; hiçbir ek paket gerekmiyor |
| macOS Anahtar Zinciri | API anahtarını dosyaya ya da kabuk geçmişine yazmadan saklamak için |
| Claude Code | Yapay zekâ kodlama asistanı; ayrıntı [Geliştirme süreci](#geliştirme-süreci) bölümünde |

Model büyüklükleri EVREN'in model sayfasından alınmıştır.

## Neler yapıldı

1. **30 resmî paragraf toplandı.** 10 kanun maddesi, 5 yönetmelik, 5 tebliğ, 10 kurum duyurusu. Her metnin kaynağı ve yayım tarihi [veri/metinler.jsonl](veri/metinler.jsonl) içinde; metinler kaynak sayfayla sağlama toplamı üzerinden karşılaştırıldı. Yeniden yayımlama koşulları kaynaklarından okundu; ayrıntı [veri/README.md](veri/README.md) dosyasında.
2. **Sadeleştirme.** [pilot.py](pilot.py) her metni sabit bir istemle glm-5.3'e gönderir: bütün bilgileri koru, bilgi ekleme, cümleleri kısalt, düz yazı yaz. İstem betiğin başında yazılıdır.
3. **Okunabilirlik.** [atesman.py](atesman.py) özgün ve sade metnin Ateşman puanını hesaplar. Formülün tanımlamadığı ayrıntılar (rakamla yazılan sayılar, kısaltmalar, cümle sınırları) için seçilen kurallar dosyanın başında ve [Ateşman hesabı](#ateşman-hesabı) bölümünde.
4. **Anlam korunumu, iki yönde.** Her metin 3-6 bilgi maddesine ayrılır ve Clef'e her madde için tek bir evet/hayır sorusu sorulur:
   - *Korunum:* özgün metnin maddesi sade metinde duruyor mu? Özgün metinlerin 139 maddesi referans olarak önceden yazıldı ([veri/maddeler.jsonl](veri/maddeler.jsonl)); sadeleştiren modelden bağımsızdır.
   - *Ekleme:* sade metnin maddesi özgün metinde var mı? Yoksa sade metin bilgi eklemiş demektir. Sade metnin maddelerini glm-5.3 çıkarır.
5. **İnsan denetimi için araç.** [isaretle.py](isaretle.py) 30 çifti tek tek gösterir (terminalde ya da tarayıcıda düğmeli bir sayfada); değerlendirici Clef'in kararını görmeden "anlam korunmuş: evet / kısmen / hayır" diye işaretler. Bu ölçümde işaretlemeyi bir insan değil, yapay zekâ asistanı yaptı; kararlar "asistan değerlendirmesi" olarak ayrı kaydedildi ve ayrı raporlandı.
6. **Rapor.** `python3 pilot.py rapor` bütün ölçümleri hesaplar ve [ciktilar/rapor.md](ciktilar/rapor.md) dosyasına metin bazında tablo yazar.
7. **Sınamalar.** [tests/](tests) altındaki sınamalar Ateşman hesabını yayımlanmış değerlerle, istemciyi ve bütün akışı yerel bir sahte sunucuyla sınar; EVREN'e ya da Anahtar Zinciri'ne dokunmaz.

### Tipli karar sorusu

Clef metin üretmez; bir metin ve bir dizi soru alır, her soru için evet olasılığı döndürür. Bu projede her bilgi maddesi ayrı bir soru olarak gönderildi:

```json
{
  "model": "clef",
  "state": "(sade metin)",
  "questions": {
    "m1": {
      "type": "noul",
      "instructions": "Bu metin şu bilgiyi veriyor mu? Bilgi: «Tüketici on dört gün içinde sözleşmeden cayabilir.» Aynı anlam başka sözcüklerle anlatılmışsa evet. Bilgi metinde yoksa, eksikse ya da metindekiyle çelişiyorsa hayır."
    }
  }
}
```

Olasılığı 0,5 ve üstü olan yanıt evet sayıldı. Çift düzeyindeki Clef kararı şöyle türetildi: özgünün bütün maddeleri korunmuş ve sade metnin hiçbir maddesi karşılıksız değilse **evet**; özgünün maddelerinin yarısından azı korunmuşsa **hayır**; diğer durumlarda **kısmen**.

## Sonuçlar

Ölçüm 28 Kasım 2026'da yapıldı. Clef yanıtlarında eşik 0,5. Metin bazında tablo [ciktilar/rapor.md](ciktilar/rapor.md) dosyasında.

### Okunabilirlik

| | Özgün | Sade |
|---|---|---|
| Ateşman puanı, ortanca | 19,3 | 46,4 |
| Ateşman puanı, ortalama | 11,9 | 41,6 |
| Cümle sayısı (30 metin) | 76 | 112 |
| Cümle başına sözcük, ortanca | 23,9 | 15,2 |
| Sözcük başına hece, ortanca | 2,84 | 2,69 |
| Toplam sözcük | 1.794 | 1.766 |

| Düzey | Özgün | Sade |
|---|---|---|
| Çok zor (30'un altı) | 22 | 5 |
| Zor (30-49) | 7 | 11 |
| Orta güçlükte (50-69) | 1 | 14 |
| Kolay ya da çok kolay (70 ve üstü) | 0 | 0 |

Türe göre ortanca puan: kanun 26,6 → 54,7; yönetmelik 18,6 → 48,1; tebliğ 6,3 → 29,3; duyuru 11,7 → 38,0.

- **Model metni kısaltmadı, böldü.** Toplam sözcük sayısı neredeyse aynı kaldı (%2 azaldı), cümle sayısı 76'dan 112'ye çıktı. Puan artışının neredeyse tamamı cümle uzunluğundan geliyor; sözcük uzunluğu çok az değişti.
- **Hiçbir metin "kolay" olmadı.** "Tecil faizi", "zorunlu karşılık", "dezenflasyon" gibi terimler yerinde kaldıkça sözcük başına hece düşmüyor. İstem de bunu istiyordu: gündelik karşılığı olmayan terim olduğu gibi kalsın.
- **En büyük sıçrama tek cümlelik paragraflarda.** D03 (FAST limitleri) 64 sözcüklük tek cümleden altı cümleye bölündü: -80,6 → 68,7.
- **En az değişen metin T04.** Model başvuru yollarını yine tek cümlede, noktalı virgülle sıraladı (-70,2 → -65,5). Ateşman böyle bir listeyi uzun bir cümle olarak görür.

### Anlam korunumu: Clef

| Ölçüm | Sonuç |
|---|---|
| Özgün metnin maddelerinden sade metinde korunan | 137 / 139 |
| Bütün maddeleri korunan metin | 28 / 30 |
| Sade metnin maddelerinden özgün metinde karşılığı olmayan | 1 / 135 |
| Çift kararı | evet 27, kısmen 3, hayır 0 |

Clef'in yanıtları yüksek olasılıklarda toplandı: korunum yönündeki 139 maddenin 116'sı 0,9'un üstünde, ortanca 0,95. Eşiğin altında kalan üç madde şunlar:

- **K02, korunum yönü, olasılık 0,22.** Madde: "Şikâyet, her durumda başvuru tarihinden itibaren altmış gün içinde yapılmalıdır." Sade metindeki karşılığı: "Her durumda, başvuru tarihinizden itibaren altmış gün geçtikten sonra şikâyet edemezsiniz."
- **D10, korunum yönü, olasılık 0,38.** Madde: "Genç nüfusta işsizlik oranı kadınlarda %23,3 olarak tahmin edildi." Sade metindeki karşılığı: "Bu yaş grubunda işsizlik oranı erkeklerde %10,4, kadınlarda %23,3 olarak hesaplandı."
- **Y02, ekleme yönü, olasılık 0,39.** Madde: "Form kullanılmadan yapılan başvurularda dilekçede varsa diğer iletişim bilgilerinin yer verilmesi zorunludur." Özgün metindeki karşılığı: "Başvuru formu kullanılmadan yapılan başvurularda; başvuru sahibinin adı, soyadı, TC Kimlik Numarası, adresi ve varsa diğer iletişim bilgileri, uyuşmazlık değeri ve talebi ile şikayet edilene ilişkin bilgilere yer verilmesi zorunludur."

Üçünde de bilgi karşı metinde duruyor: ilkinde süre olumsuz cümleyle söylenmiş, ikincisinde sayı aynı ama "tahmin edildi" "hesaplandı" olmuş, üçüncüsü özgün metinde neredeyse aynı sözcüklerle yazılı.

Ayrı bir sayım: özgün metinlerde rakamla yazılmış 57 sayının 56'sı sade metinde aynen duruyor. Eksik olan, Y01'de düşürülen bir madde atfıdır ("5 inci maddenin birinci fıkrasının (g) bendi").

### Asistan değerlendirmesi (insan denetimi değil)

Planda 30 metin çiftini (özgün ve sade) bir insanın okuyup işaretlemesi vardı ve araç bunun için hazırlandı; bu ölçümde yapılmadı. Aşağıdaki kararlar yapay zekâ asistanına (Claude) aittir; **bu bir insan denetimi değildir.** Asistan kararlarını işaretleme sayfası üzerinden, bir insana sorulacak soru ve ölçütle verdi ([ciktilar/asistan.jsonl](ciktilar/asistan.jsonl)). Kararlar kör değildir: asistan Clef'in sonuçlarını daha önce görmüştü.

Ölçüt: önemli bilgilerin hepsi doğru aktarılmış ve bilgi eklenmemişse **evet**; ana fikir duruyor ama bir bilgi eksik, bulanık ya da eklenmişse **kısmen**; önemli bir bilgi yanlışsa ya da ana fikir değişmişse **hayır**.

| | Clef: evet | Clef: kısmen | Clef: hayır |
|---|---|---|---|
| **Asistan: evet** | 22 | 3 | 0 |
| **Asistan: kısmen** | 5 | 0 | 0 |
| **Asistan: hayır** | 0 | 0 | 0 |

- İki değerlendirici 30 çiftin 22'sinde aynı kararı verdi; bunların hepsi ikisinin de "evet" dediği çiftler. Cohen kappa -0,14: uyum şansla beklenenden iyi değil.
- Sorunlu bulunan çiftler hiç kesişmiyor. Clef K02, Y02 ve D10'u; asistan K03, K09, T01, T03 ve D05'i işaretledi.

Asistanın "kısmen" dediği beş çift ve notları:

| Metin | Asistanın notu |
|---|---|
| K03 | Özgündeki "niteliklerinden ötürü bir yıldan az süren" koşulu, tüm mevsimlik veya kampanya işleri bir yıldan kısa sürermiş gibi genellenmiş. |
| K09 | Özgündeki "temin edilen mal veya hizmetler" ifadesi "satın alınan mal veya hizmetler" olarak daraltılmış. |
| T01 | Özgündeki "yayımı tarihinden itibaren yapılacak müracaatlara" ifadesi "yayım tarihinden sonra yapılan başvurularla" şeklinde değişmiş. |
| T03 | Özgündeki "menşeli ürün" (menşe ülkesi) ifadesi "gelen ürünler" şeklinde genişletilmiş/bulanıklaşmış. |
| D05 | Özgündeki "parasal aktarım mekanizmasını" ifadesi, özgünde olmayan "faiz artışlarının ekonomiye etkisini" şeklinde yorumlanmış/eklenmiş. |

Eşik değişince tablo şöyle değişiyor:

| Eşik | Clef'in "evet" demediği çift | Asistanın beş çiftinden kaçı bunların içinde |
|---|---|---|
| 0,5 | 3 | 0 |
| 0,7 | 4 | 1 (D05) |
| 0,8 | 6 | 2 |
| 0,9 | 18 | 4 |

Eşik yükseldikçe Clef asistanın işaretlediklerine yaklaşıyor, ama 0,9'da 30 çiftin 18'ini işaretliyor. Bu tablo eşiği ölçüm verisinin kendisinde arar ve asistanın kararlarını doğru sayar; iki varsayım da zayıftır.

### Örnekler

Alıntılanan özgün metinlerin kaynakları: D03, TCMB basın duyurusu 2026-36 (24 Ağustos 2026); K03, 4857 sayılı İş Kanunu, madde 53; D05, TCMB basın duyurusu 2026-52 (26 Kasım 2026). Adresleri [veri/metinler.jsonl](veri/metinler.jsonl) içindedir.

**İyi bölünen bir cümle (D03, TCMB duyurusu).** Ateşman -80,6 → 68,7; Clef ve asistan "evet" dedi.

> **Özgün:** Kullanıcıların FAST sistemine gösterdikleri ilgi ve ödemeler ekosisteminin dinamik gereksinimleri göz önünde bulundurularak, 26 Ağustos 2026 tarihi itibarıyla FAST işlem tutar limitleri, para transferleri ve Ödeme İste Katman Servisi üzerinden gerçekleştirilen ödemelerde 100.000 TL’den 300.000 TL’ye, FAST-TR Karekod kullanılarak gerçekleştirilen dinamik doğrulamalı iş yeri ödemelerinde ise 250.000 TL’den 300.000 TL’ye yükseltilecektir.
>
> **Sade:** Kullanıcılar FAST sistemine ilgi gösteriyor. Ödeme alanının ihtiyaçları da değişiyor. Bu nedenle FAST işlem tutar limitleri yükseltilecek. Yeni limitler 26 Ağustos 2026 tarihinde geçerli olacak. Para transferlerinde ve Ödeme İste Katman Servisi ile yapılan ödemelerde limit 100.000 TL'den 300.000 TL'ye çıkacak. FAST-TR Karekod ile dinamik doğrulamalı iş yeri ödemelerinde ise limit 250.000 TL'den 300.000 TL'ye yükselecek.

**Kapsam kayması (K03, İş Kanunu madde 53).** Asistan "kısmen", Clef "evet" dedi; Clef ilgili maddeye 0,95 olasılık verdi.

> **Özgün:** Niteliklerinden ötürü bir yıldan az süren mevsimlik veya kampanya işlerinde çalışanlara bu Kanunun yıllık ücretli izinlere ilişkin hükümleri uygulanmaz.
>
> **Sade:** Mevsimlik veya kampanya işleri bir yıldan kısa sürdüğü için, bu işlerde çalışanlara Kanun'daki yıllık ücretli izin kuralları uygulanmaz.

Özgün metin yalnızca niteliği gereği bir yıldan kısa süren işleri dışarıda bırakıyor; sade metin bütün mevsimlik ve kampanya işlerini bir yıldan kısa sayıyor.

**Amacın değişmesi (D05, TCMB duyurusu).** Asistan "kısmen" dedi. Clef bu bilgiye iki yönde de sınırda değer verdi (0,56 ve 0,61); 0,5 eşiğiyle "korunmuş" sayıldı.

> **Özgün:** Türkiye Cumhuriyet Merkez Bankası (TCMB), makrofinansal istikrarı ve parasal aktarım mekanizmasını desteklemek amacıyla Türk lirası mevduat için tesis edilen zorunlu karşılıklara TCMB ağırlıklı ortalama fonlama maliyetinin yüzde 86’sı yerine yüzde 90’ı oranında faiz veya telafi ödemesi yapılmasına karar vermiştir.
>
> **Sade:** Türkiye Cumhuriyet Merkez Bankası (TCMB), Türk lirası mevduat için ayrılan zorunlu karşılıklara ödediği faiz ya da telafi ödemesini artırmaya karar verdi. Bu ödeme, TCMB'nin ağırlıklı ortalama fonlama maliyetinin yüzde 86'sı yerine artık yüzde 90'ı oranında yapılacak. Amaç, finansal sistemdeki dengeleri ve faiz artışlarının ekonomiye etkisini desteklemek.

Özgün metinde faiz artışından söz edilmiyor; "parasal aktarım mekanizması" terimi yoruma dönüşmüş.

Asistanın okurken gördüğü, karara yansıtmadığı küçük kusurlar da var: iki metinde model okura "siz" diye seslendi (K02, Y02); D04'te "TCMB" kısaltması "Türkiye Cumhuriyeti Merkez Bankası" diye açıldı (kurumun adı "Türkiye Cumhuriyet Merkez Bankası"dır); D06'da aynı sözcük iki kez yazıldı.

### Hız ve kota

- **Clef:** istek başına ortanca 3,8 sn, en uzun 5,1 sn; 60 isteğin tamamı yarım dakikada bitti. İstek başına ortanca 840 girdi tokenı.
- **glm-5.3:** model boşken bir metni 5-50 saniyede sadeleştirdi. Ölçüm sırasında (cumartesi öğlen) doluydu: istekler "kapasite doldu" (HTTP 503) yanıtı alıp 15 saniyede bir yeniden denendi. Bekleme dâhil istek başına ortanca süre sadeleştirmede 324 sn, madde çıkarmada 195 sn, en uzunu 16 dakika oldu. Madde çıkarma adımındaki 30 istek 287 ret yanıtından sonra 18 dakikada tamamlandı.
- **Eşzamanlılık:** hesabın genel sınırı 8 istek. Model yoğunken EVREN glm-5.3 için hesaba 2 eşzamanlı istek payı verdi.
- **Düşünme düzeyi:** parametre verilmeden yapılan iki metinlik denemede glm-5.3 metin başına yaklaşık 3.000 düşünme tokenı harcadı ve istekler 190 ve 347 sn sürdü; 4.096 tokenlık çıktı bütçesinin çoğu düşünmeye gitti. `reasoning_effort: low` ile düşünme tokenı harcanmadı; ölçüm bu ayarla yapıldı.
- **Token:** glm-5.3'e 60 istekte yaklaşık 31 bin, Clef'e 60 istekte yaklaşık 53 bin token gitti. Günlük 15 milyonluk kotanın yüzde birinden az.
- **Ücret:** EVREN'de çıkarım 1 Aralık 2026'ya kadar ücretsizdi; sonraki fiyatlandırma ölçüm yapılırken bilinmiyordu.

## Sınırlar

Bu sonuçlar bir işaret olarak okunmalı, kanıt olarak değil.

- **Küçük örnek, tek çalıştırma.** 30 kısa paragraf var ve her adım bir kez çalıştırıldı. Oranların belirsizliği büyüktür; glm-5.3 aynı girdiye başka bir çalıştırmada farklı çıktı verebilir.
- **İnsan denetimi yok.** Sade metinlerin anlamı koruyup korumadığını bir insan okumadı. "Asistan değerlendirmesi" de bir dil modelinin kararlarıdır; doğruluğu bağımsız olarak sınanmadı. Aynı asistan metinleri seçti, bilgi maddelerini yazdı ve kararlarını Clef'in sonuçlarını gördükten sonra, tek geçişte verdi. Kendi içinde de tutarsız: aynı "itibaren → sonra" kayması T01'de "kısmen", K08'de "evet" sayıldı.
- **Bilgi maddeleri gözden geçirilmedi.** Özgün metinlerin maddelerini yapay zekâ asistanı (Claude) yazdı; bir insan denetlemedi. Korunum ölçümü bu 3-6 maddeyle sınırlıdır: madde yapılmamış bir ayrıntı kaybolursa ölçüm bunu görmez. Ekleme yönünde maddeleri sadeleştiren modelin kendisi (glm-5.3) çıkardığı için kendi eklediği bir bilgiyi madde yapmayabilir.
- **Clef eksik ile yanlışı ayırmaz.** Tek soru hem "bilgi yok" hem "bilgi çelişiyor" durumunu hayır sayar. 0,5 eşiği önceden seçildi; bu veride ne ayarlandı ne de doğrulandı.
- **Ateşman yüzeysel bir ölçüdür.** Yalnızca cümle ve sözcük uzunluğuna bakar; kısa cümlelerle yazılmış yanlış bir metin de yüksek puan alır, terimin bilinip bilinmediği puana girmez. Sayım kuralları bu projenin seçimidir; başka araçlarla hesaplanmış puanlarla doğrudan karşılaştırılmamalıdır.
- **Bağlamından koparılmış paragraflar.** Her metin tek bir fıkra ya da paragraftır; atıf yapılan maddeler ve tanımlar modele verilmedi.
- **Seçim yanlılığı.** Paragrafları asistan seçti: kısa, tek başına anlaşılır ve kişisel veri içermeyen bölümler. Tablolar, uzun bent listeleri ve "... ibaresi ... şeklinde değiştirilmiştir" türü değişiklik maddeleri dışarıda kaldı; bunlar sadeleştirmesi en zor resmî metinlerdir.
- **Duyurular iki kurumdan.** Yeniden yayımlama koşulu açık olduğu için yalnızca TCMB ve TÜİK duyuruları alındı; ikisi de ekonomi dilidir.
- **Düşük düşünme düzeyi.** glm-5.3 süre nedeniyle `reasoning_effort: low` ile çalıştırıldı; daha yüksek düzeyin sonucu değiştirip değiştirmediği ölçülmedi.
- **Hukuki geçerlilik yok.** Sade sürüm bağlayıcı metnin yerini tutmaz; bir bölümü bugün yürürlükte olmayan metinlerden üretilmiştir.

## Öğrenilenler

- **Sadeleştirme büyük ölçüde cümle bölmek demek.** Sözcük sayısı değişmedi; terimler kaldığı sürece okunabilirlik puanı "orta güçlükte" düzeyinde tıkanıyor.
- **Madde madde evet/hayır sorusu kaba bir süzgeç.** Sayı ve sürelerin yerinde olup olmadığına bakmak için hızlı ve ucuz. Ama "hangi işler", "hangi amaçla" gibi kapsam kaymalarını 0,5 eşiğinde görmedi; işaretledikleri ise başka sözcüklerle söylenmiş doğru bilgilerdi. Bu hâliyle bir insanın okumasının yerini tutmuyor.
- **Küçük eklemeler madde listesine girmiyor.** Yanlış açılan bir kısaltma ya da okura "siz" diye seslenmek, bilgi maddesi olarak sorulacak türden değil; ancak okuyan biri görür.
- **Paylaşılan altyapıda süre tahmini tutmuyor.** Yaklaşık 120 çağrılık iş 10-25 dakika diye planlandı; glm-5.3 dolu olduğu için bir saatten uzun sürdü. Yanıtları geldiği anda dosyaya yazmak ve kaldığı yerden sürmek bu yüzden eklendi.
- **Kararı kim verdiyse öyle yazılmalı.** İşaretleme aracı kararı kimin verdiğini dosya adına yazar (`insan.jsonl`, `asistan.jsonl`); rapor ikisini ayrı başlıkta gösterir.

## Sıradaki adımlar

- Gerçek insan denetimi: en az iki değerlendiriciyle, Clef'in ve asistanın kararlarını görmeden. Araç hazır: `python3 isaretle.py --web`.
- Clef sorusunun yeniden yazımı ve eşik seçimi; bunun için ölçüm setinden ayrı bir doğrulama seti.
- Kapsam ve koşul kaymalarını yakalamak için bilgi maddelerinin "kim, hangi koşulda, ne zamana kadar" biçiminde daha ince yazılması.
- glm-5.3'ün yüksek düşünme düzeyiyle ve başka bir üretici modelle karşılaştırma.
- Tek paragraf yerine belgenin bütünü; tablolar, uzun bent listeleri ve değişiklik maddeleri.

## Ateşman hesabı

Formül: `puan = 198,825 − 40,175 × (hece / sözcük) − 2,610 × (sözcük / cümle)`. Puan yükseldikçe metin kolaylaşır: 90-100 çok kolay, 70-89 kolay, 50-69 orta güçlükte, 30-49 zor, 1-29 çok zor.

Ateşman'ın 1997 tarihli makalesine ulaşılamadı; katsayılar ve aralıklar iki ikincil kaynaktan alındı ve birbiriyle karşılaştırıldı (Temur 2003, Benzer 2020). Temur'da formül `198,825 − (40,175x1 − 2,610x2)` biçiminde, yani ikinci terim artı işaretli çıkacak şekilde basılmış; Benzer'de parantezsiz. Hangisinin doğru olduğu Temur'un aynı sayfadaki tablosuyla sınandı: Ateşman'ın en kolay metin ortalamaları (sözcük başına 2,2 hece, cümle başına 4 sözcük) parantezsiz formülde tam 100, en zor metin ortalamaları (3,0 hece, 30 sözcük) tam 0 veriyor. Bu denetim [tests/test_atesman.py](tests/test_atesman.py) içindedir.

Formül, sayıların ve kısaltmaların nasıl sayılacağını tanımlamaz; Benzer (2020) bunu açık bir sorun olarak anlatır. Burada seçilen kurallar:

- Hece sayısı sözcükteki ünlü sayısıdır.
- Rakamla yazılan sayı okunduğu gibi sayılır: "23 Ağustos 1922" sekiz sözcüktür (yirmi üç Ağustos bin dokuz yüz yirmi iki). Benzer'in örnek cümlesi bu kuralla onun verdiği gibi 14 sözcük çıkıyor.
- Büyük harfli kısaltma sözcük gibi okunabiliyorsa ünlü sayısıyla (TÜİK: 2 hece), okunamıyorsa harf harf sayılır (TCMB: 4 hece).
- Cümle nokta, soru işareti, ünlem ya da satır sonuyla biter; "5. maddesi" gibi ardından küçük harf gelen nokta cümle bitirmez.

Ateşman'ın ölçeği 1-100 arasıdır. Tek cümlelik uzun resmî paragraflar bu ölçeğin altında, eksi puan alır; bu puanlar olduğu gibi raporlandı ve "çok zor" sayıldı.

## Yeniden üretme

Gereken: Python 3.9 ya da üstü ve `glm-5.3` ile `clef` modellerine açık bir EVREN "LLM Çıkarım" anahtarı.

### Anahtar

Betikler anahtarı sırayla `EVREN_API_KEY` ortam değişkeninde, macOS Anahtar Zinciri'ndeki `evren-sade-turkce-key` kaydında ve gizli giriş isteminde arar. Anahtara benzemeyen bir değer hiçbir yere gönderilmez. Anahtarı bir kez kaydetmek ve token harcamadan denetlemek için:

```bash
python3 evren.py --save-key
```

```bash
python3 evren.py --denetle
```

### Ölçüm

`--send` verilmezse hiçbir şey gönderilmez; betik yalnızca hazırladığı ilk isteği gösterir. Yarıda kalan adım yeniden çalıştırılınca kaldığı yerden sürer. Adımlar çıktı dosyalarına ekleme yaptığı için sıfırdan başlamak isteyen önce `ciktilar/` klasörünü boşaltmalıdır.

```bash
python3 pilot.py sadelestir --send
```

```bash
python3 pilot.py maddeler --send
```

```bash
python3 pilot.py anlam --send
```

```bash
python3 isaretle.py --web
```

```bash
python3 pilot.py rapor
```

`isaretle.py --web` işaretleme sayfasını <http://127.0.0.1:8765> adresinde açar; `--web` verilmezse aynı sorular terminalde sorulur. Kararları bir insan değil bir yapay zekâ asistanı veriyorsa `--degerlendiren asistan` eklenir. Ham yanıtlar ve kararlar depoda olduğu için son komut anahtar gerektirmeden çalışır. glm-5.3 aynı girdiye her seferinde aynı çıktıyı vermeyebilir; yeniden üretilen sayılar buradakilerden biraz farklı çıkabilir.

Tek bir metnin puanı için:

```bash
python3 atesman.py "Ölçülecek metin buraya yazılır."
```

### Sınamalar

```bash
python3 tests/run_all.py
```

Sınamalar şunları denetler: Ateşman formülünün kaynaktaki uç değerleri, hece ve sayı okuma kuralları, cümle sınırları; hız sınırında ve bağlantı kopmasında yeniden deneme, kullanım şartları kabul edilmemişken durma, anahtara benzemeyen değerin gönderilmemesi, paralel gönderimde her yanıtın kendi isteğiyle eşleşmesi ve eşzamanlılık sınırı; kesik gelen model yanıtının atlanıp yeniden denenmesi, anlam sorularının iki yönde doğru metne gitmesi, işaretleme aracının (terminal ve tarayıcı) kaldığı yerden sürmesi ve Clef'in kararını göstermemesi, asistan kararlarının insan kararlarından ayrı tutulması ve rapor sayımlarının elle hesaplanan değerlerle aynı olması.

## Depo yapısı

| Dosya | İçerik |
|---|---|
| `pilot.py` | Akışın adımları: `sadelestir`, `maddeler`, `anlam`, `rapor`; sabit istemler burada |
| `evren.py` | EVREN istemcisi: anahtar yönetimi, yeniden denemeli ve paralel gönderim |
| `atesman.py` | Ateşman okunabilirlik puanı |
| `isaretle.py` | İnsan denetimi için işaretleme aracı (terminal ya da tarayıcı sayfası) |
| `veri/metinler.jsonl` | 30 resmî metin, kaynak ve yayım bilgileriyle |
| `veri/maddeler.jsonl` | Özgün metinlerin bilgi maddeleri (referans; asistan yazdı) |
| `veri/README.md` | Metinlerin nasıl alındığı ve yeniden yayımlama koşulları |
| `ciktilar/sade.jsonl` | glm-5.3'ün sade sürümleri ve ham yanıtları |
| `ciktilar/maddeler.jsonl` | glm-5.3'ün sade metinlerden çıkardığı bilgi maddeleri ve ham yanıtlar |
| `ciktilar/clef.jsonl` | Clef'in madde bazında olasılıkları ve ham yanıtlar |
| `ciktilar/asistan.jsonl` | Asistanın çift bazında kararları ve notları (insan denetimi değildir); bir insan işaretlerse kararları `ciktilar/insan.jsonl` dosyasına yazılır |
| `ciktilar/rapor.md` | `pilot.py rapor` çıktısı ve metin bazında tablo |
| `tests/` | Ağa çıkmadan çalışan sınamalar |

Ham yanıtlardan hesap bakiyesi alanı silinmiştir; başka hiçbir alan değiştirilmemiştir.

## Geliştirme süreci

Bu proje bir yapay zekâ kodlama asistanı (Claude Code) ile birlikte geliştirildi. Konuyu proje sahibi seçti ve ölçümler onun EVREN hesabıyla çalıştırıldı. Metinleri kaynaklardan asistan topladı; bilgi maddelerini, kodu ve bu belgeyi büyük ölçüde o yazdı; sade metinlerin anlam değerlendirmesini de o yaptı. İstemci kodu, aynı sahibin [afet-triyaj](https://github.com/gorkemio/afet-triyaj) projesinden uyarlandı.

## Lisans

Bu depodaki kod [MIT lisansı](LICENSE) ile sunulur. `veri/` klasöründeki resmî metinler bu lisansın kapsamında değildir; her biri kendi kaynağının koşullarına tabidir (ayrıntı [veri/README.md](veri/README.md) dosyasında; TCMB metinlerinin ticari kullanımı TCMB'nin yazılı iznini gerektirir).

## Kaynaklar

- Ateşman, E. (1997). Türkçede okunabilirliğin ölçülmesi. *Dil Dergisi*, 58, 71-74. (Ulaşılamadı; aşağıdaki iki kaynak üzerinden.)
- Temur, T. (2003). Okunabilirlik (readability) kavramı. *TÜBAR*, XIII, Bahar 2003. Formül ve düzey tablosu s. 177-178. <https://dergipark.org.tr/en/download/article-file/156766>
- Benzer, A. (2020). Yapay zekâya dayalı okunabilirlik formülüne doğru bir adım. *Araştırma ve Deneyim Dergisi*, 5(1). Formül, düzey tablosu ve sayım sorunları. <https://dergipark.org.tr/en/download/article-file/1162032>
- 5846 sayılı Fikir ve Sanat Eserleri Kanunu, madde 31: <https://www.mevzuat.gov.tr/mevzuat?MevzuatNo=5846&MevzuatTur=1&MevzuatTertip=3>
- EVREN LLM çıkarım sayfası ve API belgesi: <https://evren.ssyz.org.tr/llm-inference>, <https://evren-llmapi.ssyz.org.tr/docs>
