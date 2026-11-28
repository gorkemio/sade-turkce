#!/usr/bin/env python3
"""İnsan denetimi: özgün ve sade metin çiftlerini okuyup anlamın korunup korunmadığını işaretler.

    python3 isaretle.py --web   # tarayıcıda düğmeli sayfa: http://127.0.0.1:8765
    python3 isaretle.py         # terminalde: e = evet, k = kısmen, h = hayır

İki yol da aynı soruyu sorar ve Clef'in kararını göstermez. Yanıtlar anında
ciktilar/insan.jsonl dosyasına yazılır; araç kapatılıp yeniden açılırsa kaldığı
yerden sürer. 30 çift yaklaşık yarım saat sürer.

Kararları bir insan değil de bir yapay zekâ asistanı veriyorsa --degerlendiren asistan
eklenir; kayıtlar ciktilar/asistan.jsonl dosyasına gider ve ayrı raporlanır.

Yalnızca standart kütüphaneyi kullanır.
"""

from __future__ import annotations

import argparse
import datetime
import json
import shutil
import sys
import textwrap
import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
YANITLAR = {"e": "evet", "k": "kismen", "h": "hayir"}
KARAR_ADI = {"evet": "evet", "kismen": "kısmen", "hayir": "hayır"}
OLCUT = """Soru: Sade metin, özgün metnin anlamını koruyor mu?

  e = evet    Önemli bilgilerin hepsi (süre, sayı, koşul, kim ne yapar) doğru
              aktarılmış ve özgün metinde olmayan bir bilgi eklenmemiş.
  k = kısmen  Ana fikir duruyor ama bir bilgi eksik, bulanık ya da eklenmiş.
  h = hayır   Önemli bir bilgi yanlış ya da metnin ana fikri değişmiş.

Üslubu değil anlamı değerlendir. Diğer tuşlar: g = önceki çifte dön, ç = çık."""

SAYFA = """<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Anlam korunmuş mu?</title>
<style>
  :root { color-scheme: light dark; --kenar: #8886; }
  body { font: 16px/1.55 system-ui, sans-serif; margin: 0 auto; max-width: 70rem; padding: 1rem 1.25rem 3rem; }
  h1 { font-size: 1.1rem; margin: 0 0 .5rem; }
  h1:focus { outline: none; }
  dl { font-size: .9rem; margin: 0 0 1rem; display: grid; grid-template-columns: max-content 1fr; gap: .15rem .75rem; }
  dt { font-weight: 600; } dd { margin: 0; }
  .ciftler { display: grid; grid-template-columns: repeat(auto-fit, minmax(19rem, 1fr)); gap: 1rem; }
  section { border: 1px solid var(--kenar); border-radius: .5rem; padding: .75rem 1rem; }
  h2 { font-size: .8rem; letter-spacing: .06em; margin: 0 0 .4rem; }
  section p { margin: 0 0 .6rem; }
  .dugmeler { display: flex; flex-wrap: wrap; gap: .6rem; margin: 1rem 0 .5rem; align-items: center; }
  button { font: inherit; padding: .55rem 1.1rem; border-radius: .45rem; border: 1px solid var(--kenar); cursor: pointer; }
  button[aria-pressed="true"] { outline: 3px solid Highlight; }
  button:focus-visible, input:focus-visible { outline: 3px solid Highlight; outline-offset: 2px; }
  .geri { margin-left: auto; }
  label { display: block; font-size: .9rem; margin-bottom: .25rem; }
  input[type=text] { font: inherit; padding: .5rem .6rem; width: min(100%, 36rem); border: 1px solid var(--kenar); border-radius: .4rem; }
  #durum { font-size: .9rem; min-height: 1.5em; }
  kbd { border: 1px solid var(--kenar); border-radius: .25rem; padding: 0 .3rem; font-size: .85em; }
</style>
</head>
<body>
<main>
  <h1 id="baslik" tabindex="-1">Yükleniyor…</h1>
  <div id="govde" hidden>
    <dl>
      <dt>Evet</dt><dd>Önemli bilgilerin hepsi (süre, sayı, koşul, kim ne yapar) doğru aktarılmış ve özgünde olmayan bir bilgi eklenmemiş.</dd>
      <dt>Kısmen</dt><dd>Ana fikir duruyor ama bir bilgi eksik, bulanık ya da eklenmiş.</dd>
      <dt>Hayır</dt><dd>Önemli bir bilgi yanlış ya da metnin ana fikri değişmiş.</dd>
    </dl>
    <div class="ciftler">
      <section aria-labelledby="h-ozgun"><h2 id="h-ozgun">ÖZGÜN METİN</h2><div id="ozgun"></div></section>
      <section aria-labelledby="h-sade"><h2 id="h-sade">SADE METİN</h2><div id="sade"></div></section>
    </div>
    <div class="dugmeler" role="group" aria-label="Sade metin özgün metnin anlamını koruyor mu?">
      <button type="button" data-karar="evet">Evet <kbd>E</kbd></button>
      <button type="button" data-karar="kismen">Kısmen <kbd>K</kbd></button>
      <button type="button" data-karar="hayir">Hayır <kbd>H</kbd></button>
      <button type="button" class="geri" id="geri">Önceki çift <kbd>G</kbd></button>
    </div>
    <form id="not-formu" hidden>
      <label for="not">Neyin eksik ya da yanlış olduğunu bir cümleyle yaz (boş bırakılabilir)</label>
      <input type="text" id="not" autocomplete="off">
      <button type="submit">Kaydet ve ilerle</button>
    </form>
  </div>
  <p id="durum" role="status"></p>
</main>
<script type="module">
const veri = await (await fetch("veri")).json();
const el = (id) => document.getElementById(id);
const dugmeler = [...document.querySelectorAll("[data-karar]")];
let sira = veri.ciftler.findIndex((c) => !(c.id in veri.kararlar));
if (sira < 0) sira = veri.ciftler.length;
let secili = null;

function paragraflar(kap, metin) {
  kap.replaceChildren(...metin.split("\\n").filter((s) => s.trim()).map((s) => Object.assign(document.createElement("p"), { textContent: s })));
}

function goster() {
  secili = null;
  el("not-formu").hidden = true;
  el("not").value = "";
  dugmeler.forEach((d) => d.setAttribute("aria-pressed", "false"));
  const isaretli = Object.keys(veri.kararlar).length;
  if (sira >= veri.ciftler.length) {
    el("govde").hidden = true;
    el("baslik").textContent = "Hepsi tamam: " + isaretli + "/" + veri.ciftler.length + " çift işaretlendi";
    el("durum").textContent = "Yanıtlar kaydedildi. Bu sayfayı kapatabilirsin.";
  } else {
    const cift = veri.ciftler[sira];
    el("govde").hidden = false;
    el("baslik").textContent = "[" + (sira + 1) + "/" + veri.ciftler.length + "] " + cift.id + ": " + cift.baslik;
    paragraflar(el("ozgun"), cift.ozgun);
    paragraflar(el("sade"), cift.sade);
    el("geri").disabled = sira === 0;
    const onceki = veri.kararlar[cift.id];
    el("durum").textContent = isaretli + "/" + veri.ciftler.length + " çift işaretli." + (onceki ? " Bu çiftin şimdiki kaydı: " + onceki + "." : "");
  }
  el("baslik").focus();
  window.scrollTo(0, 0);
}

async function kaydet(karar, aciklama) {
  const cift = veri.ciftler[sira];
  el("durum").textContent = "Kaydediliyor…";
  try {
    const yanit = await fetch("karar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: cift.id, karar, not: aciklama }) });
    if (!yanit.ok) throw new Error("HTTP " + yanit.status);
  } catch (hata) {
    el("durum").textContent = "Kaydedilemedi (" + hata.message + "). Araç terminalde hâlâ çalışıyor mu? Yeniden dene.";
    return;
  }
  veri.kararlar[cift.id] = karar;
  sira += 1;
  goster();
}

function sec(karar) {
  if (sira >= veri.ciftler.length) return;
  if (karar === "evet") return kaydet("evet", "");
  secili = karar;
  dugmeler.forEach((d) => d.setAttribute("aria-pressed", String(d.dataset.karar === karar)));
  el("not-formu").hidden = false;
  el("not").focus();
}

function geri() {
  if (sira > 0) { sira -= 1; goster(); }
}

dugmeler.forEach((d) => d.addEventListener("click", () => sec(d.dataset.karar)));
el("geri").addEventListener("click", geri);
el("not-formu").addEventListener("submit", (olay) => { olay.preventDefault(); if (secili) kaydet(secili, el("not").value.trim()); });
document.addEventListener("keydown", (olay) => {
  if (olay.target.matches("input") || olay.metaKey || olay.ctrlKey || olay.altKey) return;
  const tus = olay.key.toLocaleLowerCase("tr");
  if (tus === "e") sec("evet");
  else if (tus === "k") sec("kismen");
  else if (tus === "h") sec("hayir");
  else if (tus === "g") geri();
  else return;
  olay.preventDefault();
});
goster();
</script>
</body>
</html>
"""


def oku(yol: Path) -> list[dict]:
    if not yol.exists():
        return []
    return [json.loads(satir) for satir in yol.read_text(encoding="utf-8").splitlines() if satir.strip()]


def satir_yaz(dosya: Path, kimlik: str, karar: str, aciklama: str) -> None:
    satir = {"id": kimlik, "karar": karar, "not": aciklama, "zaman": datetime.datetime.now().isoformat(timespec="seconds")}
    with dosya.open("a", encoding="utf-8") as cikti:
        cikti.write(json.dumps(satir, ensure_ascii=False) + "\n")


def web_sunucusu(ciftler: list[dict], sade: dict[str, str], dosya: Path, port: int) -> ThreadingHTTPServer:
    """İşaretleme sayfasını yalnızca bu bilgisayara (127.0.0.1) sunan sunucuyu kurar; başlatmaz."""
    kimlikler = {c["id"] for c in ciftler}
    kilit = threading.Lock()

    class Isleyici(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _yanit(self, kod: int, govde: bytes, tur: str) -> None:
            self.send_response(kod)
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(govde)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(govde)

        def _json(self, kod: int, veri: dict) -> None:
            self._yanit(kod, json.dumps(veri, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                return self._yanit(200, SAYFA.encode("utf-8"), "text/html; charset=utf-8")
            if self.path == "/veri":
                liste = [{"id": c["id"], "baslik": c["baslik"], "ozgun": c["metin"], "sade": sade[c["id"]]} for c in ciftler]
                return self._json(200, {"ciftler": liste, "kararlar": {s["id"]: s["karar"] for s in oku(dosya) if s["id"] in kimlikler}})
            return self._json(404, {"hata": "yok"})

        def do_POST(self):
            # Başka bir sitedeki sayfa bu adrese istek atıp kayıt ekleyemesin: tarayıcılar bu içerik türünü ön denetimsiz göndermez.
            if self.path != "/karar" or not self.headers.get("Content-Type", "").startswith("application/json"):
                return self._json(400, {"hata": "geçersiz istek"})
            try:
                veri = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8"))
                kimlik, karar, aciklama = veri["id"], veri["karar"], str(veri.get("not", "")).strip()
            except (ValueError, KeyError, TypeError):
                return self._json(400, {"hata": "geçersiz gövde"})
            if kimlik not in kimlikler or karar not in KARAR_ADI:
                return self._json(400, {"hata": "bilinmeyen çift ya da karar"})
            with kilit:
                satir_yaz(dosya, kimlik, karar, aciklama[:500])
            return self._json(200, {"kaydedildi": kimlik})

    return ThreadingHTTPServer(("127.0.0.1", port), Isleyici)


def goster(baslik: str, metin: str, genislik: int) -> None:
    print(baslik)
    for paragraf in metin.splitlines():
        print(textwrap.fill(paragraf, width=genislik, initial_indent="  ", subsequent_indent="  "))
    print()


def terminalde(ciftler: list[dict], sade: dict[str, str], dosya: Path) -> dict[str, str]:
    kararlar = {s["id"]: s["karar"] for s in oku(dosya)}  # yeniden işaretlenen çiftte son satır geçerlidir
    genislik = min(100, shutil.get_terminal_size((100, 24)).columns - 2)
    print(OLCUT)
    print(f"\n{len(ciftler)} çiftin {len(kararlar)} tanesi işaretli. Yanıtlar {dosya} dosyasına yazılır.\n")
    sira = next((i for i, c in enumerate(ciftler) if c["id"] not in kararlar), len(ciftler))
    while sira < len(ciftler):
        cift = ciftler[sira]
        print("=" * genislik)
        print(f"[{sira + 1}/{len(ciftler)}] {cift['id']}: {cift['baslik']}\n")
        goster("ÖZGÜN METİN", cift["metin"], genislik)
        goster("SADE METİN", sade[cift["id"]], genislik)
        try:
            yanit = input("Anlam korunmuş mu? e = evet, k = kısmen, h = hayır (g = geri, ç = çık): ").strip().lower()
        except EOFError:
            yanit = "ç"
        if yanit in ("ç", "c", "q"):
            break
        if yanit == "g":
            sira = max(0, sira - 1)
            continue
        if yanit not in YANITLAR:
            print("Anlaşılmadı. Yalnızca e, k, h, g ya da ç yaz ve Enter'a bas.\n")
            continue
        aciklama = ""
        if yanit != "e":
            try:
                aciklama = input("Neyin eksik ya da yanlış olduğunu bir cümleyle yaz (boş geçmek için Enter): ").strip()
            except EOFError:
                aciklama = ""
        satir_yaz(dosya, cift["id"], YANITLAR[yanit], aciklama)
        kararlar[cift["id"]] = YANITLAR[yanit]
        print()
        sira += 1
    return kararlar


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Metin çiftlerinde anlamın korunup korunmadığını işaretler.")
    parser.add_argument("--metinler", type=Path, default=HERE / "veri" / "metinler.jsonl")
    parser.add_argument("--cikti", type=Path, default=HERE / "ciktilar")
    parser.add_argument("--web", action="store_true", help="Terminal yerine tarayıcıda düğmeli sayfa aç")
    parser.add_argument("--degerlendiren", choices=["insan", "asistan"], default="insan", help="Kararları kim veriyor; kayıt dosyasının adını belirler (insan.jsonl ya da asistan.jsonl)")
    parser.add_argument("--port", type=int, default=8765, help="--web için kapı numarası")
    args = parser.parse_args(argv)

    sade = {s["id"]: s["sade"] for s in oku(args.cikti / "sade.jsonl")}
    ciftler = [m for m in oku(args.metinler) if m["id"] in sade]
    if not ciftler:
        raise SystemExit("Sadeleştirilmiş metin yok; önce 'python3 pilot.py sadelestir --send' çalıştırılmalı.")
    dosya = args.cikti / f"{args.degerlendiren}.jsonl"  # yapay zekâ kararları insan kararlarıyla aynı dosyaya girmesin
    args.cikti.mkdir(parents=True, exist_ok=True)
    dosya.touch()

    if args.web:
        sunucu = web_sunucusu(ciftler, sade, dosya, args.port)
        print(f"İşaretleme sayfası: http://127.0.0.1:{sunucu.server_port}  (durdurmak için Ctrl-C)", flush=True)
        try:
            sunucu.serve_forever()
        except KeyboardInterrupt:
            print()
        finally:
            sunucu.server_close()
        kararlar = {s["id"]: s["karar"] for s in oku(dosya)}
    else:
        kararlar = terminalde(ciftler, sade, dosya)

    sayim = Counter(kararlar.values())
    print(f"İşaretlenen çift: {len(kararlar)}/{len(ciftler)} (" + ", ".join(f"{KARAR_ADI[k]} {sayim[k]}" for k in KARAR_ADI) + ")")
    if len(kararlar) >= len(ciftler):
        print("Hepsi tamam. Sonuçlar için: python3 pilot.py rapor")
    else:
        print("Kaldığın yerden sürdürmek için aynı komutu yeniden çalıştır.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
