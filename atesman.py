#!/usr/bin/env python3
"""Ateşman okunabilirlik puanı (Türkçe metinler için).

    puan = 198,825 - 40,175 x (hece / sözcük) - 2,610 x (sözcük / cümle)

Puan yükseldikçe metin kolaylaşır: 90-100 çok kolay, 70-89 kolay, 50-69 orta
güçlükte, 30-49 zor, 1-29 çok zor. Formül ve aralıklar Ateşman (1997) kaynaklıdır;
katsayılar iki ikincil kaynaktan doğrulandı (ayrıntı README'de).

Formül sayıların, kısaltmaların ve cümle sınırlarının nasıl sayılacağını
tanımlamaz. Buradaki seçimler:

- Hece sayısı sözcükteki ünlü sayısıdır.
- Rakamla yazılan sayı okunduğu gibi yazıya çevrilir: "23" -> "yirmi üç",
  "%8,4" -> "yüzde sekiz virgül dört", "300.000" -> "üç yüz bin".
- Büyük harfli kısaltma sözcük gibi okunabiliyorsa ünlü sayısıyla (TÜİK: 2),
  okunamıyorsa harf harf sayılır (TCMB: 4). İki harfli kısaltmalar hep harf harf
  sayılır; bu yüzden tamamı büyük harfle yazılmış başlıklar için uygun değildir.
- Cümle nokta, soru işareti, ünlem ya da satır sonuyla biter; ardından büyük harf
  ya da rakam gelmeyen nokta (ör. "5. maddesi") cümle bitirmez.

    python3 atesman.py "Ölçülecek metin."
    python3 atesman.py --dosya metin.txt

Yalnızca standart kütüphaneyi kullanır.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

UNLULER = frozenset("aeıioöuüâîûAEIİOÖUÜÂÎÛ")
BIRLER = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
ONLAR = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
BUYUKLER = ["", "bin", "milyon", "milyar", "trilyon"]

SAYI = re.compile(r"(%\s?)?(\d{1,3}(?:\.\d{3})+(?!\d)|\d+)(,\d+)?")
BINLIK = re.compile(r"\d{1,3}(?:\.\d{3})+")
SOZCUK = re.compile(r"[^\W\d_]+(?:[’'][^\W\d_]+)*")
# Nokta, ardından boşluk ve büyük harf ya da rakam geliyorsa cümle sınırı adayıdır.
SINIR = re.compile(r"([.!?…]+)([\"”’')\]]*)\s+(?=[\"“‘'(\[]*[A-ZÇĞİÖŞÜÂÎÛ0-9])")
# Ardından büyük harf gelse de cümle bitirmeyen kısaltmalar.
KISALTMALAR = frozenset({"md", "bkz", "no", "dr", "prof", "doç", "av", "sn", "sy", "yrd", "örn", "tel", "cad", "sok", "mah"})
LISTE_IMI = re.compile(r"[(\[]?(?:\d{1,3}|[a-zçğıöşü])[)\]]?")
# Türkçede sözcük sonunda bulunabilen ünsüz çiftleri; başka bir çiftle biten kısaltma sözcük gibi okunamaz.
SON_CIFTLER = frozenset({"LÇ", "LK", "LP", "LT", "NÇ", "NK", "NT", "RÇ", "RK", "RP", "RS", "RT", "ST", "ŞT", "FT", "KS", "NS"})
DUZEYLER = [(90, "çok kolay"), (70, "kolay"), (50, "orta güçlükte"), (30, "zor")]


def sayi_oku(n: int) -> str:
    """Tam sayının Türkçe okunuşu: 1922 -> "bin dokuz yüz yirmi iki"."""
    if n == 0:
        return "sıfır"
    parcalar: list[str] = []
    grup_no = 0
    while n > 0:
        n, grup = divmod(n, 1000)
        if grup:
            yuzler, kalan = divmod(grup, 100)
            onlar, birler = divmod(kalan, 10)
            sozcukler = []
            if yuzler:
                sozcukler += ([BIRLER[yuzler]] if yuzler > 1 else []) + ["yüz"]
            if onlar:
                sozcukler.append(ONLAR[onlar])
            if birler:
                sozcukler.append(BIRLER[birler])
            if grup_no == 1 and grup == 1:
                sozcukler = []  # "bir bin" denmez
            if grup_no:
                sozcukler.append(BUYUKLER[grup_no])
            parcalar = sozcukler + parcalar
        grup_no += 1
    return " ".join(parcalar)


def _rakam_oku(rakamlar: str) -> str:
    """Rakam dizisinin okunuşu; baştaki sıfırlar ayrı ayrı okunur ("05" -> "sıfır beş")."""
    kalan = rakamlar.lstrip("0")
    sozcukler = ["sıfır"] * (len(rakamlar) - len(kalan))
    if kalan and len(kalan) <= 15:
        sozcukler.append(sayi_oku(int(kalan)))
    elif kalan:  # okunamayacak kadar uzun dizi rakam rakam okunur
        sozcukler += [BIRLER[int(ch)] or "sıfır" for ch in kalan]
    return " ".join(sozcukler)


def sayilari_ac(metin: str) -> str:
    """Metindeki rakamları okunuşlarıyla değiştirir; ek varsa son sözcüğe bitişik kalır."""

    def ac(m: re.Match) -> str:
        yuzde, tam, kesir = m.groups()
        if BINLIK.fullmatch(tam):
            tam = tam.replace(".", "")
        okunus = _rakam_oku(tam)
        if kesir:
            okunus += " virgül " + _rakam_oku(kesir[1:])
        return (" yüzde " if yuzde else " ") + okunus

    return SAYI.sub(ac, metin)


def _harf_harf_okunur(govde: str) -> bool:
    """Büyük harfli kısaltma sözcük gibi okunamıyorsa True (TCMB, ABD, TL)."""
    if not 2 <= len(govde) <= 5 or not govde.isupper():
        return False
    if len(govde) == 2:
        return True
    kalip = "".join("V" if ch in UNLULER else "C" for ch in govde)
    if "V" not in kalip or kalip.startswith("CC") or "CCC" in kalip:
        return True
    return kalip.endswith("CC") and govde[-2:] not in SON_CIFTLER


def hece_say(sozcuk: str) -> int:
    """Sözcüğün hece sayısı: ünlü sayısı; okunamayan kısaltmada harf sayısı."""
    govde, _, ek = sozcuk.replace("'", "’").partition("’")
    unlu = sum(ch in UNLULER for ch in govde)
    hece = len(govde) if _harf_harf_okunur(govde) else (unlu or len(govde))
    return hece + sum(ch in UNLULER for ch in ek)


def sozcukler(metin: str) -> list[str]:
    """Sayılar okunuşuna çevrildikten sonraki sözcükler."""
    return SOZCUK.findall(sayilari_ac(metin))


def cumleler(metin: str) -> list[str]:
    """Metni cümlelere böler; içinde sözcük olmayan parçalar atılır."""
    parcalar: list[str] = []
    for satir in metin.splitlines():
        satir = satir.strip()
        bas = 0
        for m in SINIR.finditer(satir):
            onceki = satir[bas : m.start()].strip()
            belirtecler = re.findall(r"[^\W_]+", onceki)
            son = belirtecler[-1] if belirtecler else ""
            if LISTE_IMI.fullmatch(onceki):
                continue  # "1." ya da "a)" gibi liste imi cümle değildir
            if m.group(1) == "." and (son.lower() in KISALTMALAR or (len(son) == 1 and son.isupper())):
                continue  # "T.C. Merkez Bankası", "md. 5" gibi kısaltmalar
            parcalar.append(satir[bas : m.end(2)].strip())
            bas = m.end()
        parcalar.append(satir[bas:].strip())
    return [p for p in parcalar if sozcukler(p)]


def duzey(puan: float) -> str:
    for alt_sinir, ad in DUZEYLER:
        if puan >= alt_sinir:
            return ad
    return "çok zor"


def formul(hece_sozcuk: float, sozcuk_cumle: float) -> float:
    """Ateşman (1997): x1 hece olarak ortalama sözcük, x2 sözcük olarak ortalama cümle uzunluğu."""
    return 198.825 - 40.175 * hece_sozcuk - 2.610 * sozcuk_cumle


def olc(metin: str) -> dict:
    """Metnin sayımlarını ve Ateşman puanını döndürür."""
    sozcuk_listesi = sozcukler(metin)
    cumle = len(cumleler(metin))
    if not sozcuk_listesi or not cumle:
        raise ValueError("Metinde sayılacak sözcük yok.")
    hece = sum(hece_say(s) for s in sozcuk_listesi)
    x1, x2 = hece / len(sozcuk_listesi), len(sozcuk_listesi) / cumle
    puan = formul(x1, x2)
    return {
        "puan": round(puan, 1),
        "duzey": duzey(puan),
        "olcek_disi": not 1 <= puan <= 100,  # Ateşman'ın ölçeği 1-100 arasıdır
        "sozcuk": len(sozcuk_listesi),
        "hece": hece,
        "cumle": cumle,
        "hece_sozcuk": round(x1, 2),
        "sozcuk_cumle": round(x2, 1),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Türkçe bir metnin Ateşman okunabilirlik puanını hesaplar.")
    parser.add_argument("metin", nargs="?", help="Ölçülecek metin")
    parser.add_argument("--dosya", type=Path, help="Metnin okunacağı UTF-8 dosya")
    args = parser.parse_args(argv)
    if args.dosya:
        metin = args.dosya.read_text(encoding="utf-8")
    elif args.metin:
        metin = args.metin
    else:
        parser.error("Bir metin ya da --dosya ver.")
    sonuc = olc(metin)
    disi = " (ölçek dışı)" if sonuc["olcek_disi"] else ""
    print(f"Ateşman puanı: {sonuc['puan']} - {sonuc['duzey']}{disi}")
    print(
        f"{sonuc['cumle']} cümle, {sonuc['sozcuk']} sözcük, {sonuc['hece']} hece; "
        f"sözcük başına {sonuc['hece_sozcuk']} hece, cümle başına {sonuc['sozcuk_cumle']} sözcük"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
