# Veri: 30 resmî metin

`metinler.jsonl` içinde 30 kısa resmî paragraf var: 10 kanun maddesi, 5 yönetmelik, 5 tebliğ ve 10 kurum duyurusu (6 TCMB, 4 TÜİK). Hepsi resmen yayımlanmış kamu metinleridir; hiçbiri kişisel veri içermez (duyurulardaki kurul üyesi ve imza sahibi adlarının geçtiği paragraflar bilerek alınmadı).

## Alanlar

| Alan | İçerik |
|---|---|
| `id` | K = kanun, Y = yönetmelik, T = tebliğ, D = duyuru |
| `tur` | `kanun`, `yonetmelik`, `teblig`, `duyuru` |
| `baslik` | Belgenin adı ve alınan bölüm (madde, fıkra ya da paragraf) |
| `kaynak` | Metnin alındığı sayfanın adresi |
| `yayim_tarihi`, `yayim` | Belgenin resmen yayımlandığı tarih ve sayı |
| `erisim_tarihi` | Metnin kaynaktan alındığı gün |
| `metin` | Kaynaktaki paragraf; yalnızca boşluklar tek boşluğa indirildi |
| `sha256_16` | `metin` alanının SHA-256 özetinin ilk 16 hanesi |

`maddeler.jsonl` her metin için 3-6 bilgi maddesi içerir (toplam 139): metnin verdiği kural, süre, sayı, koşul ya da sonuç, tek başına anlaşılır kısa cümleler hâlinde. Maddeleri yapay zekâ asistanı (Claude) özgün metinlerden yazdı; bir insan gözden geçirmedi. Sade metnin bu bilgileri koruyup korumadığı bu maddeler üzerinden sorulur.

## Metinler nasıl alındı

Her paragraf, kaynak sayfada tarayıcıda görünen metinden bir başlangıç ve bir bitiş ifadesi arasındaki kesintisiz parça olarak alındı. Fıkra numarası, "(Değişik: …)" notu ve dipnot imi parçanın dışında bırakıldı; parçanın içinde hiçbir sözcük değiştirilmedi. Özet (`sha256_16`) kaynak sayfada hesaplandı ve bu dosyadaki metinle karşılaştırıldı; 30 metnin hepsi 28 Kasım 2026'da birebir eşleşti.

Kanunlar Mevzuat Bilgi Sistemi'ndeki güncel (işlenmiş) hâlleriyle, yönetmelik ve tebliğler Resmî Gazete'de yayımlandıkları günkü hâlleriyle alındı. Bu yüzden bir bölümü bugün yürürlükte olmayabilir ya da değişmiş olabilir (örneğin 2014 tarihli Tüketici Hakem Heyetleri Yönetmeliği). **Bu dosya hukuki bilgi kaynağı değildir**; güncel metin için kaynağa bakın.

## Yeniden yayımlama koşulları

Koşullar varsayılmadı, 28 Kasım 2026'da kaynaklarından okundu:

- **Kanun, yönetmelik ve tebliğler (K, Y, T).** 5846 sayılı Fikir ve Sanat Eserleri Kanunu, madde 31: "Resmen yayımlanan veya ilan olunan kanun, Cumhurbaşkanlığı kararnamesi, yönetmelik, tebliğ, genelge ve kazai kararların çoğaltılması, yayılması, işlenmesi veya her hangi bir suretle bunlardan faydalanma serbesttir." Kaynak: <https://www.mevzuat.gov.tr/mevzuat?MevzuatNo=5846&MevzuatTur=1&MevzuatTertip=3>
- **TCMB duyuruları (D01-D06).** TCMB Kullanım Şartları: "Sitede yer alan bilgiler, kaynak gösterilmek suretiyle yayımlanabilir; ancak bu bilgilerin ticari amaçlarla kullanımı TCMB’nin yazılı iznine tabidir." Kaynak: <https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Bottom+Menu/Diger/Kullanim+Sartlari>
- **TÜİK haber bültenleri (D07-D10).** TÜİK Yasal Uyarı: "İnternet sitemizden, yayınlarımızdan veya veri tabanlarımızdan elde edilen verilerin, kaynak gösterilmek suretiyle herhangi bir izine gerek duymaksızın yeniden kullanımı mümkündür." Kaynak: <https://www.tuik.gov.tr/Kurumsal/Yasal_Uyari>

Kurum duyuruları FSEK madde 31'de sayılmaz; bu yüzden yalnızca sitesinde kaynak göstererek yayımlamaya açıkça izin veren iki kurumdan duyuru alındı. Koşulları okunan e-Devlet Kapısı ise yazılı izin istiyor ve yalnızca alıntıya izin veriyor; oradan metin alınmadı. Başka kurumların duyuruları, koşulları tek tek doğrulanmadığı için kapsam dışında bırakıldı.

Sonuç olarak bu klasördeki metinler deponun MIT lisansının kapsamında **değildir**: her metin kendi kaynağının koşullarına tabidir. TCMB metinlerinin ticari amaçla kullanımı TCMB'nin yazılı iznini gerektirir. Bu açıklama hukuki görüş değildir.

`ciktilar/` klasöründeki sade sürümler bir dil modelinin çıktısıdır; ilgili kurumların metni değildir ve onların görüşünü yansıtmaz.
