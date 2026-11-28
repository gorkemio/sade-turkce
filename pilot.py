#!/usr/bin/env python3
"""Resmî metni sade Türkçeye çevirme pilotu.

Adımlar sırayla çalıştırılır; her adım bir öncekinin çıktısını okur:

    python3 pilot.py sadelestir --send   # glm-5.3 her metnin sade Türkçe sürümünü yazar
    python3 pilot.py maddeler --send     # glm-5.3 sade metinlerden bilgi maddeleri çıkarır
    python3 pilot.py anlam --send        # Clef her maddenin karşı metinde bulunup bulunmadığını yanıtlar
    python3 pilot.py rapor               # okunabilirlik, anlam korunumu ve insan-Clef uyumu

Özgün metinlerin bilgi maddeleri veri/maddeler.jsonl içinde hazır durur (referans);
sade metinlerin maddeleri her çalıştırmada değiştiği için modelle çıkarılır.

--send verilmezse hiçbir şey gönderilmez; yalnızca hazırlanan ilk istek gösterilir.
Yarıda kalan adım yeniden çalıştırılınca kaldığı yerden sürer. Önce iki metinde
denemek için --limit 2 eklenir. Anahtar için: python3 evren.py --save-key

Yalnızca standart kütüphaneyi kullanır.
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import atesman
import evren

HERE = Path(__file__).resolve().parent
URETIM_MODELI = "glm-5.3"
KARAR_MODELI = "clef"
MAX_TOKENS = 4096  # düşünen modellerde düşünme de bu bütçeden harcanır
# Parametre gönderilmeyince glm-5.3 metin başına yaklaşık 3.000 düşünme tokenı harcadı ve 3-6 dakika sürdü.
DUSUNME = "low"
SOHBET_ZAMAN_ASIMI = 600  # sn; glm-5.3 yoğun saatlerde saniyede 10-20 token üretiyor
KARAR_ZAMAN_ASIMI = 120
EN_COK_MADDE = 6
KARARLAR = ("evet", "kismen", "hayir")
KARAR_ADI = {"evet": "evet", "kismen": "kısmen", "hayir": "hayır", None: "-"}
TUR_ADI = {"kanun": "kanun", "yonetmelik": "yönetmelik", "teblig": "tebliğ", "duyuru": "duyuru"}

SADE_SISTEM = "Resmî Türkçe metinleri, anlamını değiştirmeden sade Türkçeye çeviren dikkatli bir editörsün."
SADE_ISTEM = """Aşağıdaki resmî metni, lise mezunu bir okurun ilk okuyuşta anlayacağı sade Türkçeyle yeniden yaz.

Kurallar:
- Metindeki bütün bilgileri koru: süreler, sayılar, oranlar, tarihler, koşullar, istisnalar ve kimin ne yapacağı değişmesin.
- Metinde olmayan hiçbir bilgi, örnek, yorum ya da tavsiye ekleme.
- Uzun cümleleri böl; kısa ve etken cümleler kur.
- Eski ya da hukuki sözcüklerin yerine gündelik karşılıklarını kullan; gündelik karşılığı olmayan terimi olduğu gibi bırak.
- Düz yazı yaz: başlık, madde imi, numaralı liste ya da kalın yazı kullanma.
- Yalnızca sade metni yaz; açıklama, giriş cümlesi ya da not ekleme.

Metin:
{metin}"""

MADDE_SISTEM = "Metinlerdeki bilgileri eksiksiz ve yorumsuz listeleyen dikkatli bir okursun."
MADDE_ISTEM = """Aşağıdaki metnin verdiği temel bilgileri madde madde yaz.

Kurallar:
- En az 3, en çok 6 madde yaz.
- Her madde tek bir bilgi içeren, tek başına anlaşılır, kısa ve tam bir cümle olsun: bir kural, süre, sayı, oran, koşul ya da sonuç.
- Yalnızca metinde yazan bilgileri kullan; yorum, çıkarım ya da dış bilgi ekleme.
- Zamir kullanma; kimin ya da neyin kastedildiğini her maddede açıkça yaz.
- Her satıra bir madde yaz ve satırı "- " ile başlat. Başka hiçbir şey yazma.

Metin:
{metin}"""

SORU = (
    "Bu metin şu bilgiyi veriyor mu? Bilgi: «{madde}» Aynı anlam başka sözcüklerle anlatılmışsa evet. "
    "Bilgi metinde yoksa, eksikse ya da metindekiyle çelişiyorsa hayır."
)


def oku(yol: Path) -> list[dict]:
    if not yol.exists():
        return []
    return [json.loads(satir) for satir in yol.read_text(encoding="utf-8").splitlines() if satir.strip()]


def sohbet_istegi(model: str, sistem: str, kullanici: str, dusunme: str | None = None) -> tuple[str, dict]:
    govde = {
        "model": model,
        "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": kullanici}],
        "max_tokens": MAX_TOKENS,
        "temperature": 0,
    }
    if dusunme and dusunme != "yok":
        govde["reasoning_effort"] = dusunme
    return f"{evren.API_BASE}/chat/completions", govde


def icerik(yanit: dict) -> tuple[str, str]:
    """Sohbet yanıtındaki metni ve bitiş nedenini döndürür; düşünme izi metne katılmaz."""
    secenekler = yanit.get("choices") or [{}]
    secenek = secenekler[0] if isinstance(secenekler[0], dict) else {}
    metin = (secenek.get("message") or {}).get("content") or ""
    metin = re.sub(r"<think>.*?</think>", "", metin, flags=re.S).strip()
    return metin, secenek.get("finish_reason") or ""


def maddeleri_ayikla(metin: str) -> list[str]:
    """Model çıktısındaki satırları madde listesine çevirir; madde imleri ve numaralar atılır."""
    maddeler = []
    for satir in metin.splitlines():
        satir = re.sub(r"^\s*(?:[-–•*]+|\d{1,2}[.)])\s*", "", satir).strip()
        if satir:
            maddeler.append(satir)
    return maddeler[:EN_COK_MADDE]


def karar_istegi(model: str, durum: str, maddeler: list[str]) -> tuple[str, dict]:
    sorular = {f"m{i}": {"type": "noul", "instructions": SORU.format(madde=madde)} for i, madde in enumerate(maddeler, 1)}
    return f"{evren.API_BASE}/systemone", {"model": model, "state": durum, "questions": sorular}


def olasiliklar(yanit: dict, adet: int) -> list[float] | None:
    """Clef yanıtındaki evet olasılıklarını soru sırasıyla döndürür; biri eksikse None."""
    yanitlar = yanit.get("answers") or {}
    degerler = [(yanitlar.get(f"m{i}") or {}).get("noul") for i in range(1, adet + 1)]
    return degerler if all(isinstance(d, (int, float)) for d in degerler) else None


def secilen(args: argparse.Namespace, satirlar: list[dict]) -> list[dict]:
    if args.id:
        satirlar = [s for s in satirlar if s["id"] in set(args.id)]
    return satirlar[: args.limit] if args.limit else satirlar


def gonder(args: argparse.Namespace, istekler: list, dosya: Path, satir_yap, zaman_asimi: int) -> int:
    """İstekleri gönderir, her yanıtı geldiği anda dosyaya ekler. --send yoksa yalnızca ilk isteği gösterir."""
    if not istekler:
        print("Bu adımda gönderilecek istek kalmadı.")
        return 0
    if not args.send:
        adres, govde, _ = istekler[0]
        print(f"Kuru çalıştırma: {len(istekler)} istek hazır. Hiçbir şey gönderilmedi.")
        print(f"İlk istek: POST {adres}")
        print(json.dumps(govde, ensure_ascii=False, indent=2))
        print("Göndermek için --send ekle.")
        return 0
    anahtar = evren.find_key(args.anahtar_kaydi)
    dosya.parent.mkdir(parents=True, exist_ok=True)
    yazilan, atlanan, basladi = 0, [], time.monotonic()
    with dosya.open("a", encoding="utf-8") as cikti, (dosya.parent / "atlanan.jsonl").open("a", encoding="utf-8") as hatali:
        for (_, _, etiket), yanit, saniye in evren.send_all(istekler, anahtar, args.workers, zaman_asimi):
            yanit = evren.without_balance(yanit)
            satir = satir_yap(etiket, yanit)
            kisa = etiket if isinstance(etiket, str) else " ".join(str(e) for e in etiket[:2])
            if satir is None:
                atlanan.append(kisa)
                hatali.write(json.dumps({"adim": args.adim, "etiket": etiket, "yanit": yanit}, ensure_ascii=False) + "\n")
            else:
                satir.update(saniye=round(saniye, 1), yanit=yanit)
                cikti.write(json.dumps(satir, ensure_ascii=False) + "\n")
                cikti.flush()
                yazilan += 1
            print(f"{yazilan + len(atlanan)}/{len(istekler)} tamamlandı ({kisa}, {saniye:.0f} sn)", file=sys.stderr)
    sure = time.monotonic() - basladi
    print(f"{yazilan} yanıt {dosya.name} dosyasına yazıldı. Süre: {sure:.0f} sn, en çok {min(args.workers, evren.MAX_WORKERS)} eşzamanlı istek.")
    if atlanan:
        print(f"UYARI: {len(atlanan)} yanıt boş, kesik ya da eksik geldi ve yazılmadı: {atlanan}. Ham hali atlanan.jsonl dosyasında; adımı yeniden çalıştırınca bunlar yeniden denenir.")
    return 1 if atlanan else 0


def adim_sadelestir(args: argparse.Namespace) -> int:
    bitmis = {s["id"] for s in oku(args.cikti / "sade.jsonl")}
    bekleyen = [m for m in secilen(args, oku(args.metinler)) if m["id"] not in bitmis]
    istekler = [(*sohbet_istegi(args.model or URETIM_MODELI, SADE_SISTEM, SADE_ISTEM.format(metin=m["metin"]), args.reasoning_effort), m["id"]) for m in bekleyen]

    def satir_yap(kimlik: str, yanit: dict) -> dict | None:
        sade, bitis = icerik(yanit)
        return {"id": kimlik, "sade": sade, "bitis": bitis} if sade and bitis != "length" else None

    return gonder(args, istekler, args.cikti / "sade.jsonl", satir_yap, SOHBET_ZAMAN_ASIMI)


def adim_maddeler(args: argparse.Namespace) -> int:
    """Sade metinlerin bilgi maddelerini modele çıkartır. Özgün metinlerin maddeleri veri/maddeler.jsonl içinde hazırdır."""
    bitmis = {s["id"] for s in oku(args.cikti / "maddeler.jsonl")}
    bekleyen = [s for s in secilen(args, oku(args.cikti / "sade.jsonl")) if s["id"] not in bitmis]
    istekler = [(*sohbet_istegi(args.model or URETIM_MODELI, MADDE_SISTEM, MADDE_ISTEM.format(metin=s["sade"]), args.reasoning_effort), s["id"]) for s in bekleyen]

    def satir_yap(kimlik: str, yanit: dict) -> dict | None:
        metin, bitis = icerik(yanit)
        maddeler = maddeleri_ayikla(metin)
        return {"id": kimlik, "maddeler": maddeler} if maddeler and bitis != "length" else None

    return gonder(args, istekler, args.cikti / "maddeler.jsonl", satir_yap, SOHBET_ZAMAN_ASIMI)


def adim_anlam(args: argparse.Namespace) -> int:
    ozgun = {m["id"]: m["metin"] for m in oku(args.metinler)}
    ozgun_maddeleri = {s["id"]: s["maddeler"] for s in oku(args.maddeler)}
    sade_maddeleri = {s["id"]: s["maddeler"] for s in oku(args.cikti / "maddeler.jsonl")}
    bitmis = {(s["id"], s["yon"]) for s in oku(args.cikti / "clef.jsonl")}
    istekler = []
    for sade in secilen(args, oku(args.cikti / "sade.jsonl")):
        kimlik = sade["id"]
        # korunum: özgündeki bilgi sade metinde duruyor mu; ekleme: sade metindeki bilgi özgünde var mı
        for yon, durum, liste in (("korunum", sade["sade"], ozgun_maddeleri.get(kimlik)), ("ekleme", ozgun[kimlik], sade_maddeleri.get(kimlik))):
            if liste and (kimlik, yon) not in bitmis:
                istekler.append((*karar_istegi(args.model or KARAR_MODELI, durum, liste), [kimlik, yon, liste]))

    def satir_yap(etiket: list, yanit: dict) -> dict | None:
        degerler = olasiliklar(yanit, len(etiket[2]))
        return {"id": etiket[0], "yon": etiket[1], "maddeler": etiket[2], "olasiliklar": degerler} if degerler else None

    return gonder(args, istekler, args.cikti / "clef.jsonl", satir_yap, KARAR_ZAMAN_ASIMI)


def clef_karari(korunan: int, toplam: int, desteksiz: int) -> str:
    """Madde düzeyindeki yanıtları çift düzeyinde tek karara indirir."""
    if korunan == toplam and desteksiz == 0:
        return "evet"
    return "hayir" if korunan * 2 < toplam else "kismen"


def kappa(ciftler: list[tuple[str, str]]) -> float | None:
    """Cohen kappa: iki değerlendiricinin şansa göre düzeltilmiş uyumu. Hesaplanamıyorsa None."""
    if not ciftler:
        return None
    n = len(ciftler)
    gozlenen = sum(a == b for a, b in ciftler) / n
    birinci, ikinci = Counter(a for a, _ in ciftler), Counter(b for _, b in ciftler)
    beklenen = sum(birinci[k] * ikinci[k] for k in KARARLAR) / (n * n)
    return None if beklenen >= 1 else (gozlenen - beklenen) / (1 - beklenen)


def olcumler(metinler: list[dict], sade: list[dict], clef: list[dict], insan: list[dict], esik: float, asistan: list[dict] = ()) -> list[dict]:
    """Metin bazında ölçümler: okunabilirlik, Clef'in madde kararları, insan ve asistan kararları."""
    sade_metin = {s["id"]: s["sade"] for s in sade}
    yanitlar = {(s["id"], s["yon"]): s["olasiliklar"] for s in clef}
    insan_karari = {s["id"]: s for s in insan}  # aynı çift yeniden işaretlendiyse son satır geçerlidir
    asistan_karari = {s["id"]: s for s in asistan}
    satirlar = []
    for metin in metinler:
        kimlik = metin["id"]
        if kimlik not in sade_metin:
            continue
        satir = {"id": kimlik, "tur": metin["tur"], "once": atesman.olc(metin["metin"]), "sonra": atesman.olc(sade_metin[kimlik])}
        korunum, ekleme = yanitlar.get((kimlik, "korunum")), yanitlar.get((kimlik, "ekleme"))
        if korunum:
            satir["madde"] = len(korunum)
            satir["korunan"] = sum(p >= esik for p in korunum)
        if ekleme:
            satir["sade_madde"] = len(ekleme)
            satir["desteksiz"] = sum(p < esik for p in ekleme)
        if korunum and ekleme:  # çift kararı için iki yön de gerekir
            satir["clef"] = clef_karari(satir["korunan"], satir["madde"], satir["desteksiz"])
        if kimlik in insan_karari:
            satir["insan"] = insan_karari[kimlik]["karar"]
        if kimlik in asistan_karari:
            satir["asistan"] = asistan_karari[kimlik]["karar"]
        satirlar.append(satir)
    return satirlar


def oran(pay: int, payda: int) -> str:
    return f"{pay}/{payda}" + (f" (%{100 * pay / payda:.0f})" if payda else "")


def ozet(satirlar: list[dict], sade: list[dict], clef: list[dict]) -> list[str]:
    """Raporun özet satırlarını üretir."""
    cikti = []
    turler = Counter(s["tur"] for s in satirlar)
    cikti.append(f"Sadeleştirilen metin: {len(satirlar)} (" + ", ".join(f"{TUR_ADI.get(t, t)} {n}" for t, n in turler.items()) + ")")

    once, sonra = [s["once"]["puan"] for s in satirlar], [s["sonra"]["puan"] for s in satirlar]
    cikti += ["", "OKUNABİLİRLİK (Ateşman puanı; yüksek puan kolay metin demektir)"]
    cikti.append(f"  Ortanca puan: {statistics.median(once):.1f} -> {statistics.median(sonra):.1f}; ortalama: {statistics.mean(once):.1f} -> {statistics.mean(sonra):.1f}")
    for tur in turler:
        a = [s["once"]["puan"] for s in satirlar if s["tur"] == tur]
        b = [s["sonra"]["puan"] for s in satirlar if s["tur"] == tur]
        cikti.append(f"    {TUR_ADI.get(tur, tur)}: ortanca {statistics.median(a):.1f} -> {statistics.median(b):.1f}")
    cikti.append(f"  Puanı yükselen metin: {oran(sum(b > a for a, b in zip(once, sonra)), len(satirlar))}")
    duzey_once, duzey_sonra = Counter(s["once"]["duzey"] for s in satirlar), Counter(s["sonra"]["duzey"] for s in satirlar)
    adlar = ["çok zor", "zor", "orta güçlükte", "kolay", "çok kolay"]
    cikti.append("  Düzey dağılımı (önce -> sonra): " + ", ".join(f"{ad} {duzey_once[ad]} -> {duzey_sonra[ad]}" for ad in adlar))
    cikti.append(
        f"  Cümle başına sözcük (ortanca): {statistics.median(s['once']['sozcuk_cumle'] for s in satirlar):.1f} -> {statistics.median(s['sonra']['sozcuk_cumle'] for s in satirlar):.1f}; "
        f"sözcük başına hece (ortanca): {statistics.median(s['once']['hece_sozcuk'] for s in satirlar):.2f} -> {statistics.median(s['sonra']['hece_sozcuk'] for s in satirlar):.2f}"
    )
    sozcuk_once, sozcuk_sonra = sum(s["once"]["sozcuk"] for s in satirlar), sum(s["sonra"]["sozcuk"] for s in satirlar)
    cikti.append(f"  Toplam sözcük: {sozcuk_once} -> {sozcuk_sonra} (%{100 * (sozcuk_sonra - sozcuk_once) / sozcuk_once:+.0f})")

    korunumlu = [s for s in satirlar if "korunan" in s]
    eklemeli = [s for s in satirlar if "desteksiz" in s]
    olculen = [s for s in satirlar if "clef" in s]
    cikti += ["", f"ANLAM KORUNUMU (Clef; korunum {len(korunumlu)}, ekleme {len(eklemeli)} metinde ölçüldü)"]
    if korunumlu:
        cikti.append(f"  Özgün metindeki bilgi maddelerinden sade metinde korunan: {oran(sum(s['korunan'] for s in korunumlu), sum(s['madde'] for s in korunumlu))}")
        cikti.append(f"  Bütün maddeleri korunan metin: {oran(sum(s['korunan'] == s['madde'] for s in korunumlu), len(korunumlu))}")
    if eklemeli:
        cikti.append(f"  Sade metindeki maddelerden özgün metinde karşılığı olmayan: {oran(sum(s['desteksiz'] for s in eklemeli), sum(s['sade_madde'] for s in eklemeli))}")
        cikti.append(f"  En az bir karşılıksız maddesi olan metin: {oran(sum(s['desteksiz'] > 0 for s in eklemeli), len(eklemeli))}")
    if olculen:
        kararlar = Counter(s["clef"] for s in olculen)
        cikti.append("  Clef'e göre çift kararı: " + ", ".join(f"{KARAR_ADI[k]} {kararlar[k]}" for k in KARARLAR))
    if not korunumlu and not eklemeli:
        cikti.append("  Clef yanıtı yok; önce 'maddeler' ve 'anlam' adımlarını çalıştır.")

    cikti += ["", "İNSAN DENETİMİ"]
    cikti += uyum(satirlar, "insan", "insan") or ["  Henüz işaretleme yok; 'python3 isaretle.py --web' ile yapılır."]
    asistan_satirlari = uyum(satirlar, "asistan", "asistan")
    if asistan_satirlari:
        cikti += ["", "ASİSTAN DEĞERLENDİRMESİ (yapay zekâ asistanının kararları; insan denetimi değildir)"] + asistan_satirlari

    cikti += ["", "SÜRE"]
    for ad, sureler in (("Sadeleştirme (glm-5.3)", [s["saniye"] for s in sade if "saniye" in s]), ("Anlam sorusu (Clef)", [s["saniye"] for s in clef if "saniye" in s])):
        if sureler:
            cikti.append(f"  {ad}: istek başına ortanca {statistics.median(sureler):.1f} sn, en uzun {max(sureler):.1f} sn ({len(sureler)} istek)")
    return cikti


def uyum(satirlar: list[dict], alan: str, ad: str) -> list[str]:
    """Bir değerlendiricinin (insan ya da asistan) karar dağılımını ve Clef ile uyumunu yazar; kararı yoksa boş döner."""
    isaretli = [s for s in satirlar if alan in s]
    if not isaretli:
        return []
    kararlar = Counter(s[alan] for s in isaretli)
    cikti = [f"  İşaretlenen çift: {oran(len(isaretli), len(satirlar))}: " + ", ".join(f"{KARAR_ADI[k]} {kararlar[k]}" for k in KARARLAR)]
    ortak = [(s[alan], s["clef"]) for s in isaretli if "clef" in s]
    if ortak:
        k = kappa(ortak)
        cikti.append(f"  Clef ile aynı karar: {oran(sum(a == b for a, b in ortak), len(ortak))}")
        cikti.append(f"  Yalnızca 'evet' / 'evet değil' ayrımında aynı karar: {oran(sum((a == 'evet') == (b == 'evet') for a, b in ortak), len(ortak))}")
        cikti.append("  Cohen kappa (üç sınıf): " + ("hesaplanamıyor (iki taraf da tek sınıf kullanmış)" if k is None else f"{k:.2f}"))
        sayim = Counter(ortak)
        cikti.append(f"  Tablo (satır {ad}, sütun Clef: evet / kısmen / hayır):")
        for a in KARARLAR:
            cikti.append(f"    {KARAR_ADI[a]:<7}" + "".join(f"{sayim[(a, b)]:>4}" for b in KARARLAR))
        farkli = [f"{s['id']} ({ad} {KARAR_ADI[s[alan]]}, Clef {KARAR_ADI[s['clef']]})" for s in isaretli if "clef" in s and s[alan] != s["clef"]]
        if farkli:
            cikti.append("  Ayrışan çiftler: " + ", ".join(farkli))
    return cikti


def tablo(satirlar: list[dict]) -> list[str]:
    """Metin bazında Markdown tablosu."""
    cikti = [
        "| Metin | Tür | Ateşman önce | Ateşman sonra | Korunan madde | Karşılıksız madde | Clef | Asistan | İnsan |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for s in satirlar:
        korunan = f"{s['korunan']}/{s['madde']}" if "korunan" in s else "-"
        desteksiz = f"{s['desteksiz']}/{s['sade_madde']}" if "desteksiz" in s else "-"
        cikti.append(
            f"| {s['id']} | {TUR_ADI.get(s['tur'], s['tur'])} | {s['once']['puan']} | {s['sonra']['puan']} | {korunan} | {desteksiz} | "
            f"{KARAR_ADI[s.get('clef')]} | {KARAR_ADI[s.get('asistan')]} | {KARAR_ADI[s.get('insan')]} |"
        )
    return cikti


def adim_rapor(args: argparse.Namespace) -> int:
    sade, clef = oku(args.cikti / "sade.jsonl"), oku(args.cikti / "clef.jsonl")
    satirlar = olcumler(oku(args.metinler), sade, clef, oku(args.cikti / "insan.jsonl"), args.esik, oku(args.cikti / "asistan.jsonl"))
    if not satirlar:
        raise SystemExit("Sadeleştirilmiş metin yok; önce 'python3 pilot.py sadelestir --send' çalıştır.")
    satir_listesi = ozet(satirlar, sade, clef)
    print("\n".join(satir_listesi))
    rapor = args.cikti / "rapor.md"
    rapor.write_text(
        "# Ölçüm raporu\n\n`python3 pilot.py rapor` çıktısıdır; elle düzenlenmez.\n\n```\n" + "\n".join(satir_listesi) + "\n```\n\n" + "\n".join(tablo(satirlar)) + "\n",
        encoding="utf-8",
    )
    print(f"\nMetin bazında tablo: {rapor}")
    return 0


ADIMLAR = {"sadelestir": adim_sadelestir, "maddeler": adim_maddeler, "anlam": adim_anlam, "rapor": adim_rapor}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resmî metinleri sade Türkçeye çevirir ve anlamın korunup korunmadığını ölçer.")
    parser.add_argument("adim", choices=list(ADIMLAR), help="Çalıştırılacak adım")
    parser.add_argument("--send", action="store_true", help="İstekleri gerçekten gönder; verilmezse yalnızca ilk istek gösterilir")
    parser.add_argument("--limit", type=int, help="Yalnızca ilk N metni işle (deneme için)")
    parser.add_argument("--id", nargs="+", help="Yalnızca bu kimlikteki metinleri işle (ör. K01 D03)")
    parser.add_argument("--workers", type=int, default=evren.MAX_WORKERS, help=f"Aynı anda gönderilecek istek sayısı (en çok {evren.MAX_WORKERS})")
    parser.add_argument("--model", help="Adımın varsayılan modeli yerine kullanılacak model")
    parser.add_argument("--reasoning-effort", default=DUSUNME, help=f"glm-5.3 için düşünme düzeyi: low ya da high (varsayılan {DUSUNME}); 'yok' verilirse parametre gönderilmez")
    parser.add_argument("--esik", type=float, default=0.5, help="Clef yanıtının evet sayılması için en düşük olasılık")
    parser.add_argument("--metinler", type=Path, default=HERE / "veri" / "metinler.jsonl", help="Kaynak metinler")
    parser.add_argument("--maddeler", type=Path, default=HERE / "veri" / "maddeler.jsonl", help="Özgün metinlerin bilgi maddeleri (referans)")
    parser.add_argument("--cikti", type=Path, default=HERE / "ciktilar", help="Çıktı klasörü")
    parser.add_argument("--anahtar-kaydi", default=evren.KEYCHAIN_SERVICE, help="Anahtar Zinciri'ndeki kaydın adı")
    args = parser.parse_args(argv)
    return ADIMLAR[args.adim](args)


if __name__ == "__main__":
    sys.exit(main())
