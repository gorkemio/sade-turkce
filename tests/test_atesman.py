"""Ateşman hesabını ağa çıkmadan sınar; beklenen değerler yayımlanmış kaynaklardan alınmıştır."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import atesman  # noqa: E402

# 1: formül. Temur (2003, s. 178) Ateşman'ın en kolay ve en zor metin ortalamalarını verir:
# sözcük başına 2,2 hece ve cümle başına 4 sözcük; 3,0 hece ve 30 sözcük. Formül bu uçlarda 100 ve 0 vermeli.
assert abs(atesman.formul(2.2, 4) - 100) < 1e-9, atesman.formul(2.2, 4)
assert abs(atesman.formul(3.0, 30) - 0) < 1e-9, atesman.formul(3.0, 30)
assert abs(atesman.formul(2.6, 10) - (198.825 - 104.455 - 26.1)) < 1e-9
print("1 geçti: formül, kaynaktaki en kolay (100) ve en zor (0) metin ortalamalarını veriyor")

# 2: düzey aralıkları (Ateşman 1997; Temur 2003 ve Benzer 2020'deki tablo)
beklenen = {100: "çok kolay", 90: "çok kolay", 89.9: "kolay", 70: "kolay", 69: "orta güçlükte", 50: "orta güçlükte", 49: "zor", 30: "zor", 29: "çok zor", 1: "çok zor", -20: "çok zor"}
for puan, ad in beklenen.items():
    assert atesman.duzey(puan) == ad, (puan, atesman.duzey(puan))
print("2 geçti: düzey aralıkları")

# 3: hece sayısı ünlü sayısıdır
for sozcuk, hece in {"tren": 1, "araba": 3, "kanguru": 3, "hâlükârda": 4, "Türkiye’de": 4, "şikâyette": 4, "idarî": 3, "iş": 1}.items():
    assert atesman.hece_say(sozcuk) == hece, (sozcuk, atesman.hece_say(sozcuk))
print("3 geçti: hece sayımı")

# 4: kısaltmalar. Benzer (2020): TDK'ye göre büyük harfli kısaltma kısaltıldığı gibi okunur (TBMM = TeBeMeMe).
for sozcuk, hece in {"TBMM": 4, "TCMB": 4, "KDV": 3, "TL": 2, "TC": 2, "ABD": 3, "ÖSYM": 4, "TÜİK": 2, "AFAD": 2, "FAST": 1, "KEP": 1, "TÜFE": 2, "TL’den": 3, "TCMB'nin": 5, "md": 2, "B": 1, "E": 1, "MADDE": 2, "BÖLÜMÜ": 3}.items():
    assert atesman.hece_say(sozcuk) == hece, (sozcuk, atesman.hece_say(sozcuk))
print("4 geçti: okunamayan kısaltma harf harf, okunabilen ünlü sayısıyla sayılıyor")

# 5: sayıların okunuşu
for sayi, okunus in {0: "sıfır", 5: "beş", 10: "on", 14: "on dört", 100: "yüz", 104: "yüz dört", 1000: "bin", 1922: "bin dokuz yüz yirmi iki", 2026: "iki bin yirmi altı", 6502: "altı bin beş yüz iki", 300000: "üç yüz bin", 1001000: "bir milyon bin", 2967000: "iki milyon dokuz yüz altmış yedi bin"}.items():
    assert atesman.sayi_oku(sayi) == okunus, (sayi, atesman.sayi_oku(sayi))
ac = lambda metin: atesman.sayilari_ac(metin).split()  # noqa: E731
# Okunuş resmî metnin kendisinde yazılı: VUK Genel Tebliği (Sıra No: 599), "% 27,83 (yirmi yedi virgül seksen üç)".
assert ac("% 27,83") == "yüzde yirmi yedi virgül seksen üç".split(), ac("% 27,83")
assert ac("%8,4") == "yüzde sekiz virgül dört".split()
assert ac("300.000 TL’ye") == ["üç", "yüz", "bin", "TL’ye"]
assert ac("yüzde 37’den") == ["yüzde", "otuz", "yedi’den"]
assert ac("28.11.2026") == ["yirmi", "sekiz.", "on", "bir.", "iki", "bin", "yirmi", "altı"]
assert ac("6,05") == ["altı", "virgül", "sıfır", "beş"]
assert ac("15-24 yaş") == ["on", "beş-", "yirmi", "dört", "yaş"]
print("5 geçti: sayılar okundukları gibi yazıya çevriliyor")

# 6: Benzer (2020) örneği: cümle yazıldığı gibi 9, okunduğu gibi 14 sözcüktür.
ornek = "Mustafa Kemal, 23 Ağustos 1922 günü gizlice Konya’ya gitti."
assert len(ornek.split()) == 9
assert len(atesman.sozcukler(ornek)) == 14, atesman.sozcukler(ornek)
assert atesman.sozcukler(ornek)[-2:] == ["Konya’ya", "gitti"]
print("6 geçti: yayımlanmış örnek cümle 14 sözcük sayılıyor")

# 7: cümle sınırları
for metin, adet in {
    "Tüketici cayabilir. Satıcı parayı iade eder.": 2,
    "Bu Kanunun 5. maddesi uygulanır.": 1,
    "Oran %29 olarak belirlenmiştir. 6183 sayılı Kanun uygulanır.": 2,
    "T.C. Merkez Bankası karar verdi.": 1,
    "Ayrıntı için bkz. Ek-1. Başvuru ücretsizdir.": 2,
    "Limit 300.000 TL oldu! Peki neden? Çünkü talep arttı.": 3,
    "Birinci satır\nİkinci satır.\n\n- Üçüncü satır": 3,
    "1. Başvuru yazılı yapılır. 2. Cevap otuz günde verilir.": 2,
    "İşsizlik oranı %8,4 oldu. Oran erkeklerde %6,9 iken kadınlarda %11,3 oldu.": 2,
    "“Hizmet açıldı.” Kurum bunu duyurdu.": 2,
    "Sonu noktasız metin": 1,
}.items():
    assert len(atesman.cumleler(metin)) == adet, (metin, atesman.cumleler(metin))
print("7 geçti: cümle sınırları")

# 8: elle hesaplanmış küçük örnek. "Ali topu at. Ayşe ipi tut." = 2 cümle, 6 sözcük, 10 hece (2+2+1+2+2+1).
sonuc = atesman.olc("Ali topu at. Ayşe ipi tut.")
assert (sonuc["cumle"], sonuc["sozcuk"], sonuc["hece"]) == (2, 6, 10), sonuc
assert sonuc["puan"] == round(198.825 - 40.175 * 10 / 6 - 2.610 * 3, 1) == 124.0, sonuc
assert sonuc["duzey"] == "çok kolay" and sonuc["olcek_disi"] is True
try:
    atesman.olc("... 123")
    atesman.olc("")
except ValueError:
    pass
else:
    raise AssertionError("boş metin hata vermedi")
print("8 geçti: uçtan uca puan ve ölçek dışı işareti")

# 9: veri setindeki 30 resmî metnin hepsi ölçülebiliyor ve hiçbiri "kolay" çıkmıyor
veri = Path(__file__).resolve().parent.parent / "veri" / "metinler.jsonl"
satirlar = [json.loads(s) for s in veri.read_text(encoding="utf-8").splitlines() if s.strip()]
puanlar = {s["id"]: atesman.olc(s["metin"]) for s in satirlar}
assert len(puanlar) == 30
assert all(p["puan"] < 70 for p in puanlar.values()), {k: v["puan"] for k, v in puanlar.items() if v["puan"] >= 70}
assert atesman.main(["Bu bir denemedir."]) == 0
print(f"9 geçti: 30 resmî metnin puanı {min(p['puan'] for p in puanlar.values())} ile {max(p['puan'] for p in puanlar.values())} arasında")
