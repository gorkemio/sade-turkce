# Ölçüm raporu

`python3 pilot.py rapor` çıktısıdır; elle düzenlenmez.

```
Sadeleştirilen metin: 30 (kanun 10, yönetmelik 5, tebliğ 5, duyuru 10)

OKUNABİLİRLİK (Ateşman puanı; yüksek puan kolay metin demektir)
  Ortanca puan: 19.3 -> 46.4; ortalama: 11.9 -> 41.6
    kanun: ortanca 26.6 -> 54.7
    yönetmelik: ortanca 18.6 -> 48.1
    tebliğ: ortanca 6.3 -> 29.3
    duyuru: ortanca 11.7 -> 38.0
  Puanı yükselen metin: 30/30 (%100)
  Düzey dağılımı (önce -> sonra): çok zor 22 -> 5, zor 7 -> 11, orta güçlükte 1 -> 14, kolay 0 -> 0, çok kolay 0 -> 0
  Cümle başına sözcük (ortanca): 23.9 -> 15.2; sözcük başına hece (ortanca): 2.84 -> 2.69
  Toplam sözcük: 1794 -> 1766 (%-2)

ANLAM KORUNUMU (Clef; korunum 30, ekleme 30 metinde ölçüldü)
  Özgün metindeki bilgi maddelerinden sade metinde korunan: 137/139 (%99)
  Bütün maddeleri korunan metin: 28/30 (%93)
  Sade metindeki maddelerden özgün metinde karşılığı olmayan: 1/135 (%1)
  En az bir karşılıksız maddesi olan metin: 1/30 (%3)
  Clef'e göre çift kararı: evet 27, kısmen 3, hayır 0

İNSAN DENETİMİ
  Henüz işaretleme yok; 'python3 isaretle.py --web' ile yapılır.

ASİSTAN DEĞERLENDİRMESİ (yapay zekâ asistanının kararları; insan denetimi değildir)
  İşaretlenen çift: 30/30 (%100): evet 25, kısmen 5, hayır 0
  Clef ile aynı karar: 22/30 (%73)
  Yalnızca 'evet' / 'evet değil' ayrımında aynı karar: 22/30 (%73)
  Cohen kappa (üç sınıf): -0.14
  Tablo (satır asistan, sütun Clef: evet / kısmen / hayır):
    evet     22   3   0
    kısmen    5   0   0
    hayır     0   0   0
  Ayrışan çiftler: K02 (asistan evet, Clef kısmen), K03 (asistan kısmen, Clef evet), K09 (asistan kısmen, Clef evet), Y02 (asistan evet, Clef kısmen), T01 (asistan kısmen, Clef evet), T03 (asistan kısmen, Clef evet), D05 (asistan kısmen, Clef evet), D10 (asistan evet, Clef kısmen)

SÜRE
  Sadeleştirme (glm-5.3): istek başına ortanca 324.4 sn, en uzun 833.2 sn (30 istek)
  Anlam sorusu (Clef): istek başına ortanca 3.8 sn, en uzun 5.1 sn (60 istek)
```

| Metin | Tür | Ateşman önce | Ateşman sonra | Korunan madde | Karşılıksız madde | Clef | Asistan | İnsan |
|---|---|---|---|---|---|---|---|---|
| K01 | kanun | 45.5 | 59.0 | 6/6 | 0/6 | evet | evet | - |
| K02 | kanun | -15.1 | 40.9 | 4/5 | 0/3 | kısmen | evet | - |
| K03 | kanun | 49.6 | 55.5 | 4/4 | 0/3 | evet | kısmen | - |
| K04 | kanun | 14.8 | 54.7 | 5/5 | 0/6 | evet | evet | - |
| K05 | kanun | 21.8 | 54.6 | 6/6 | 0/6 | evet | evet | - |
| K06 | kanun | 31.9 | 68.2 | 4/4 | 0/4 | evet | evet | - |
| K07 | kanun | 18.3 | 44.6 | 5/5 | 0/4 | evet | evet | - |
| K08 | kanun | 47.2 | 50.4 | 6/6 | 0/6 | evet | evet | - |
| K09 | kanun | 27.3 | 35.7 | 3/3 | 0/3 | evet | kısmen | - |
| K10 | kanun | 25.8 | 61.7 | 5/5 | 0/4 | evet | evet | - |
| Y01 | yönetmelik | 4.3 | 25.0 | 4/4 | 0/3 | evet | evet | - |
| Y02 | yönetmelik | 18.6 | 35.9 | 6/6 | 1/6 | kısmen | evet | - |
| Y03 | yönetmelik | 23.3 | 48.1 | 5/5 | 0/4 | evet | evet | - |
| Y04 | yönetmelik | 16.9 | 58.2 | 5/5 | 0/6 | evet | evet | - |
| Y05 | yönetmelik | 31.7 | 52.3 | 4/4 | 0/4 | evet | evet | - |
| T01 | tebliğ | -7.6 | 54.5 | 4/4 | 0/5 | evet | kısmen | - |
| T02 | tebliğ | 6.3 | 34.9 | 5/5 | 0/5 | evet | evet | - |
| T03 | tebliğ | 11.5 | 26.4 | 4/4 | 0/3 | evet | kısmen | - |
| T04 | tebliğ | -70.2 | -65.5 | 6/6 | 0/6 | evet | evet | - |
| T05 | tebliğ | 26.2 | 29.3 | 3/3 | 0/3 | evet | evet | - |
| D01 | duyuru | 26.2 | 30.1 | 4/4 | 0/3 | evet | evet | - |
| D02 | duyuru | 20.0 | 37.7 | 6/6 | 0/6 | evet | evet | - |
| D03 | duyuru | -80.6 | 68.7 | 4/4 | 0/4 | evet | evet | - |
| D04 | duyuru | 1.8 | 37.8 | 4/4 | 0/4 | evet | evet | - |
| D05 | duyuru | -34.1 | 34.8 | 4/4 | 0/4 | evet | kısmen | - |
| D06 | duyuru | 44.1 | 50.5 | 3/3 | 0/5 | evet | evet | - |
| D07 | duyuru | -54.9 | 38.2 | 4/4 | 0/4 | evet | evet | - |
| D08 | duyuru | 3.3 | 11.3 | 6/6 | 0/6 | evet | evet | - |
| D09 | duyuru | 46.0 | 52.4 | 5/5 | 0/5 | evet | evet | - |
| D10 | duyuru | 57.6 | 61.8 | 3/4 | 0/4 | kısmen | evet | - |
