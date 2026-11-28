"""Bütün akışı (sadeleştirme, maddeler, Clef, işaretleme, rapor) sahte bir sunucuya karşı sınar."""

import builtins
import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import evren  # noqa: E402
import isaretle  # noqa: E402
import pilot  # noqa: E402

METINLER = [
    {"id": "A1", "tur": "kanun", "baslik": "Alfa Kanunu, madde 1", "metin": "Alfa metni uyarınca başvuru sahibine otuz gün içinde yazılı olarak cevap verilir. Süre uzatılamaz."},
    {"id": "A2", "tur": "kanun", "baslik": "Beta Kanunu, madde 2", "metin": "Beta metni uyarınca tüketici on dört gün içinde sözleşmeden cayabilir."},
    {"id": "A3", "tur": "teblig", "baslik": "Gama Tebliği", "metin": "Gama metni uyarınca tecil faizi oranı yıllık %29 olarak belirlenmiştir. Oran yayım tarihinde yürürlüğe girer."},
    {"id": "A4", "tur": "duyuru", "baslik": "Delta Duyurusu", "metin": "Delta metni uyarınca işlem limiti 300.000 TL’ye yükseltilecektir."},
]
ON_EK = "Bu sade metindir."
OZGUN_MADDELERI = ["Birinci özgün bilgi.", "İkinci özgün bilgi.", "Üçüncü özgün bilgi."]
# (metindeki işaret, yön, soru) -> Clef düşük olasılık versin
DUSUK = {("Beta", "korunum", "m2"), ("Gama", "korunum", "m1"), ("Gama", "korunum", "m2"), ("Delta", "ekleme", "m3")}
STATE = {"calls": [], "kes": {"Gama"}}
LOCK = threading.Lock()


def sohbet(govde):
    kullanici = govde["messages"][1]["content"]
    metin = kullanici.split("Metin:\n", 1)[1]
    if kullanici.startswith("Aşağıdaki resmî metni"):
        isaret = metin.split()[0]
        if isaret in STATE["kes"]:  # ilk denemede düşünme bütçesi bitmiş gibi davran
            STATE["kes"].discard(isaret)
            return {"choices": [{"message": {"content": "", "reasoning_content": "uzun düşünme"}, "finish_reason": "length"}]}
        icerik = f"<think>düşünüyorum</think>\n{ON_EK} {' '.join(metin.split()[:6])}."
    else:
        kaynak = "sade" if metin.startswith(ON_EK) else "özgün"
        icerik = f"- Birinci {kaynak} bilgi.\n• İkinci {kaynak} bilgi.\n3) Üçüncü {kaynak} bilgi.\n\n"
    return {"choices": [{"message": {"content": icerik}, "finish_reason": "stop"}], "usage": {"total_tokens": 50, "evren": {"credits_remaining_cr": "1050.0"}}}


def karar(govde):
    durum = govde["state"]
    yon = "korunum" if durum.startswith(ON_EK) else "ekleme"
    yanitlar = {}
    for ad in govde["questions"]:
        dusuk = any(isaret in durum and y == yon and soru == ad for isaret, y, soru in DUSUK)
        yanitlar[ad] = {"type": "noul", "noul": 0.1 if dusuk else 0.9}
    return {"model": "clef", "answers": yanitlar, "usage": {"input_tokens": 300, "evren": {"credits_remaining_cr": "1050.0"}}}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        govde = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        with LOCK:
            STATE["calls"].append({"path": self.path, "body": govde})
            yanit = karar(govde) if self.path == "/v1/systemone" else sohbet(govde)
        veri = json.dumps(yanit, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(veri)))
        self.end_headers()
        self.wfile.write(veri)


class Server(ThreadingHTTPServer):
    request_queue_size = 64


server = Server(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
evren.API_BASE = f"http://127.0.0.1:{server.server_port}/v1"
os.environ["EVREN_API_KEY"] = "evren_llm_sahte"


def calistir(modul, args, girdiler=None):
    """Modülün main işlevini çalıştırır; (çıkış kodu, çıktı) döndürür. girdiler input() yanıtlarıdır."""
    cikti, gercek = io.StringIO(), builtins.input
    kuyruk = list(girdiler or [])

    def sahte_input(istem=""):
        if not kuyruk:
            raise EOFError
        return kuyruk.pop(0)

    builtins.input = sahte_input
    try:
        with contextlib.redirect_stdout(cikti), contextlib.redirect_stderr(io.StringIO()):
            try:
                kod = modul.main(args)
            except SystemExit as exc:
                kod = exc.code
    finally:
        builtins.input = gercek
    return kod, cikti.getvalue()


# 0: yardımcı işlevler
assert pilot.maddeleri_ayikla("- a b\n* c d\n\n1. e f\n2) g h\n– i j\nk l\nm n\no p") == ["a b", "c d", "e f", "g h", "i j", "k l"]
assert pilot.icerik({"choices": [{"message": {"content": "<think>x\ny</think>\n Sade. "}, "finish_reason": "stop"}]}) == ("Sade.", "stop")
assert pilot.icerik({"choices": [{"message": {"content": None}, "finish_reason": "length"}]}) == ("", "length")
assert pilot.icerik({}) == ("", "")
assert pilot.olasiliklar({"answers": {"m1": {"noul": 0.5}, "m2": {"noul": 1}}}, 2) == [0.5, 1]
assert pilot.olasiliklar({"answers": {"m1": {"noul": 0.5}}}, 2) is None
assert [pilot.clef_karari(*u) for u in ((4, 4, 0), (4, 4, 1), (3, 4, 0), (2, 4, 0), (1, 4, 0), (0, 3, 2))] == ["evet", "kismen", "kismen", "kismen", "hayir", "hayir"]
assert pilot.kappa([("evet", "evet")] * 5) is None and pilot.kappa([]) is None
assert abs(pilot.kappa([("evet", "evet"), ("kismen", "kismen"), ("hayir", "hayir"), ("evet", "kismen")]) - 0.6363636) < 1e-6
print("0 geçti: madde ayıklama, düşünme izinin atılması, çift kararı ve kappa")

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    metinler, cikti = tmp / "metinler.jsonl", tmp / "cikti"
    metinler.write_text("".join(json.dumps(m, ensure_ascii=False) + "\n" for m in METINLER), encoding="utf-8")
    referans = tmp / "maddeler.jsonl"  # özgün metinlerin elle yazılmış bilgi maddeleri
    referans.write_text("".join(json.dumps({"id": m["id"], "maddeler": OZGUN_MADDELERI}, ensure_ascii=False) + "\n" for m in METINLER), encoding="utf-8")
    isaretleme = ["--metinler", str(metinler), "--cikti", str(cikti)]
    ortak = [*isaretleme, "--maddeler", str(referans)]
    oku = lambda ad: pilot.oku(cikti / ad)  # noqa: E731

    # 1: --send yoksa hiçbir şey gönderilmez
    kod, metin = calistir(pilot, ["sadelestir", *ortak])
    assert kod == 0 and "Kuru çalıştırma: 4 istek hazır" in metin and '"model": "glm-5.3"' in metin and STATE["calls"] == [], metin
    assert '"max_tokens": 4096' in metin and "Alfa metni" in metin
    print("1 geçti: kuru çalıştırma yalnızca ilk isteği gösteriyor")

    # 2: önce iki metin, sonra kalanlar; kesik gelen yanıt yazılmaz ve yeniden denenir
    kod, metin = calistir(pilot, ["sadelestir", *ortak, "--send", "--limit", "2"])
    assert kod == 0 and sorted(s["id"] for s in oku("sade.jsonl")) == ["A1", "A2"] and len(STATE["calls"]) == 2, (kod, metin)
    kod, metin = calistir(pilot, ["sadelestir", *ortak, "--send"])
    assert kod == 1 and "UYARI: 1 yanıt" in metin and len(STATE["calls"]) == 4, (kod, metin)
    assert sorted(s["id"] for s in oku("sade.jsonl")) == ["A1", "A2", "A4"] and [s["etiket"] for s in oku("atlanan.jsonl")] == ["A3"]
    kod, metin = calistir(pilot, ["sadelestir", *ortak, "--send"])
    assert kod == 0 and len(STATE["calls"]) == 5 and {s["id"] for s in oku("sade.jsonl")} == {"A1", "A2", "A3", "A4"}
    satir = next(s for s in oku("sade.jsonl") if s["id"] == "A1")  # yanıtlar bitiş sırasıyla yazılır
    assert satir["sade"] == f"{ON_EK} Alfa metni uyarınca başvuru sahibine otuz." and satir["bitis"] == "stop" and isinstance(satir["saniye"], float)
    assert "credits_remaining_cr" not in json.dumps(oku("sade.jsonl")) and satir["yanit"]["usage"]["total_tokens"] == 50
    kod, metin = calistir(pilot, ["sadelestir", *ortak, "--send"])
    assert kod == 0 and "gönderilecek istek kalmadı" in metin and len(STATE["calls"]) == 5
    # İstekler paralel gittiği için sunucuya varış sırası değişebilir; A1'in isteği içeriğinden bulunur.
    govde = next(c["body"] for c in STATE["calls"] if c["body"]["messages"][1]["content"].endswith(METINLER[0]["metin"]))
    assert all(c["path"] == "/v1/chat/completions" for c in STATE["calls"]) and govde["temperature"] == 0 and govde["reasoning_effort"] == "low"
    assert govde["messages"][0]["role"] == "system" and govde["max_tokens"] == 4096
    print("2 geçti: kaldığı yerden sürme, kesik yanıtın atlanıp yeniden denenmesi, bakiyenin yazılmaması")

    # 3: bilgi maddeleri yalnızca sade metinlerden modelle çıkarılır; özgününkiler referans dosyasından gelir
    STATE["calls"].clear()
    kod, metin = calistir(pilot, ["maddeler", *ortak, "--send"])
    satirlar = oku("maddeler.jsonl")
    assert kod == 0 and len(STATE["calls"]) == 4 and sorted(s["id"] for s in satirlar) == ["A1", "A2", "A3", "A4"], (kod, metin)
    assert all(c["body"]["messages"][1]["content"].split("Metin:\n", 1)[1].startswith(ON_EK) for c in STATE["calls"])
    assert all(s["maddeler"] == ["Birinci sade bilgi.", "İkinci sade bilgi.", "Üçüncü sade bilgi."] for s in satirlar)
    print("3 geçti: sade metinlerden maddeler çıkarılıyor, madde imleri ayıklanıyor")

    # 4: Clef'e iki yönde sorulur: özgünün maddeleri sade metne, sade metnin maddeleri özgün metne
    STATE["calls"].clear()
    kod, metin = calistir(pilot, ["anlam", *ortak, "--send"])
    satirlar = oku("clef.jsonl")
    assert kod == 0 and len(STATE["calls"]) == 8 and len(satirlar) == 8, (kod, metin)
    assert all(c["path"] == "/v1/systemone" and c["body"]["model"] == "clef" for c in STATE["calls"])
    korunum = next(c["body"] for c in STATE["calls"] if c["body"]["state"].startswith(f"{ON_EK} Beta"))
    assert list(korunum["questions"]) == ["m1", "m2", "m3"] and korunum["questions"]["m2"]["type"] == "noul"
    assert "«İkinci özgün bilgi.»" in korunum["questions"]["m2"]["instructions"]
    ekleme = next(c["body"] for c in STATE["calls"] if c["body"]["state"] == METINLER[1]["metin"])
    assert "«Birinci sade bilgi.»" in ekleme["questions"]["m1"]["instructions"]
    assert next(s for s in satirlar if (s["id"], s["yon"]) == ("A2", "korunum"))["olasiliklar"] == [0.9, 0.1, 0.9]
    print("4 geçti: anlam soruları iki yönde, madde başına bir evet/hayır sorusu olarak gidiyor")

    # 5: işaretleme aracı: geçersiz yanıt, geri dönme, çıkma ve kaldığı yerden sürme
    kod, metin = calistir(isaretle, isaretleme, ["e", "x", "k", "süre eksik", "g", "k", "", "h", "oran yanlış", "ç"])
    assert kod == 0 and "Anlaşılmadı" in metin and "İşaretlenen çift: 3/4" in metin and "Kaldığın yerden" in metin, metin
    assert "ÖZGÜN METİN" in metin and "SADE METİN" in metin and "[1/4] A1: Alfa Kanunu, madde 1" in metin
    assert "Clef" not in metin.replace("Clef'in kararı", "") and "0.9" not in metin
    assert [(s["id"], s["karar"], s["not"]) for s in oku("insan.jsonl")] == [("A1", "evet", ""), ("A2", "kismen", "süre eksik"), ("A2", "kismen", ""), ("A3", "hayir", "oran yanlış")]
    kod, metin = calistir(isaretle, isaretleme, ["e"])
    assert kod == 0 and "[4/4] A4" in metin and "[1/4]" not in metin and "Hepsi tamam" in metin, metin
    print("5 geçti: işaretleme aracı yanıtları anında yazıyor, kaldığı yerden sürüyor, Clef kararını göstermiyor")

    # 5b: tarayıcı sayfası çiftleri verir, kararı dosyaya yazar, geçersiz isteği reddeder
    web_cikti = tmp / "web"
    web_cikti.mkdir()
    sade_metin = {s["id"]: s["sade"] for s in oku("sade.jsonl")}
    sunucu = isaretle.web_sunucusu(METINLER, sade_metin, web_cikti / "insan.jsonl", 0)
    threading.Thread(target=sunucu.serve_forever, daemon=True).start()
    taban = f"http://127.0.0.1:{sunucu.server_port}"

    def istek(yol, govde=None, tur="application/json"):
        veri = None if govde is None else json.dumps(govde).encode("utf-8")
        try:
            with urllib.request.urlopen(urllib.request.Request(taban + yol, data=veri, headers={"Content-Type": tur} if veri else {})) as yanit:
                return yanit.status, yanit.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")

    kod, sayfa = istek("/")
    assert kod == 200 and "ÖZGÜN METİN" in sayfa and "Kısmen" in sayfa and "Clef" not in sayfa and "olasılık" not in sayfa
    kod, govde = istek("/veri")
    veri = json.loads(govde)
    assert kod == 200 and [c["id"] for c in veri["ciftler"]] == ["A1", "A2", "A3", "A4"] and veri["kararlar"] == {}
    assert veri["ciftler"][0]["ozgun"] == METINLER[0]["metin"] and veri["ciftler"][0]["sade"].startswith(ON_EK)
    assert set(veri["ciftler"][0]) == {"id", "baslik", "ozgun", "sade"}
    assert istek("/karar", {"id": "A1", "karar": "kismen", "not": " süre eksik "})[0] == 200
    assert istek("/karar", {"id": "A1", "karar": "evet"})[0] == 200
    assert istek("/karar", {"id": "A2", "karar": "belki"})[0] == 400
    assert istek("/karar", {"id": "ZZ", "karar": "evet"})[0] == 400
    assert istek("/karar", {"id": "A2", "karar": "evet"}, tur="text/plain")[0] == 400
    assert istek("/baska")[0] == 404
    assert [(s["id"], s["karar"], s["not"]) for s in pilot.oku(web_cikti / "insan.jsonl")] == [("A1", "kismen", "süre eksik"), ("A1", "evet", "")]
    assert json.loads(istek("/veri")[1])["kararlar"] == {"A1": "evet"}
    sunucu.shutdown()
    sunucu.server_close()
    print("5b geçti: tarayıcı sayfası kararları dosyaya yazıyor, geçersiz isteği reddediyor, Clef kararını göstermiyor")

    # 6: rapor: okunabilirlik, korunum, ekleme ve insan-Clef uyumu
    kod, metin = calistir(pilot, ["rapor", *ortak])
    assert kod == 0, metin
    for beklenen in (
        "Sadeleştirilen metin: 4 (kanun 2, tebliğ 1, duyuru 1)",
        "Özgün metindeki bilgi maddelerinden sade metinde korunan: 9/12 (%75)",
        "Bütün maddeleri korunan metin: 2/4 (%50)",
        "Sade metindeki maddelerden özgün metinde karşılığı olmayan: 1/12 (%8)",
        "En az bir karşılıksız maddesi olan metin: 1/4 (%25)",
        "Clef'e göre çift kararı: evet 1, kısmen 2, hayır 1",
        "İşaretlenen çift: 4/4 (%100): evet 2, kısmen 1, hayır 1",
        "Clef ile aynı karar: 3/4 (%75)",
        "Yalnızca 'evet' / 'evet değil' ayrımında aynı karar: 3/4 (%75)",
        "Cohen kappa (üç sınıf): 0.64",
        "Ayrışan çiftler: A4 (insan evet, Clef kısmen)",
        "Sadeleştirme (glm-5.3): istek başına ortanca",
    ):
        assert beklenen in metin, (beklenen, metin)
    tablo = (cikti / "rapor.md").read_text(encoding="utf-8")
    assert "| A3 | tebliğ |" in tablo and "| 1/3 | 0/3 | hayır | - | hayır |" in tablo and "| 3/3 | 1/3 | kısmen | - | evet |" in tablo, tablo
    assert "ASİSTAN DEĞERLENDİRMESİ" not in metin

    # 6b: yapay zekâ asistanının kararları ayrı dosyaya yazılır ve insan denetiminden ayrı raporlanır
    kod, metin = calistir(isaretle, [*isaretleme, "--degerlendiren", "asistan"], ["e", "e", "e", "k", ""])
    assert kod == 0 and [(s["id"], s["karar"]) for s in oku("asistan.jsonl")] == [("A1", "evet"), ("A2", "evet"), ("A3", "evet"), ("A4", "kismen")]
    assert len(oku("insan.jsonl")) == 5, "asistan kararları insan dosyasına karışmış"
    kod, metin = calistir(pilot, ["rapor", *ortak])
    asistan_bolumu = metin.split("ASİSTAN DEĞERLENDİRMESİ (yapay zekâ asistanının kararları; insan denetimi değildir)")[1]
    assert "İşaretlenen çift: 4/4 (%100): evet 3, kısmen 1, hayır 0" in asistan_bolumu and "Clef ile aynı karar: 2/4 (%50)" in asistan_bolumu, metin
    assert "Ayrışan çiftler: A2 (asistan evet, Clef kısmen), A3 (asistan evet, Clef hayır)" in asistan_bolumu, metin
    assert "Clef ile aynı karar: 3/4 (%75)" in metin.split("ASİSTAN DEĞERLENDİRMESİ")[0], "insan bölümü değişmiş"
    assert "| 3/3 | 1/3 | kısmen | kısmen | evet |" in (cikti / "rapor.md").read_text(encoding="utf-8")
    satirlar = pilot.olcumler(METINLER, oku("sade.jsonl"), oku("clef.jsonl"), [], 0.5)
    assert satirlar[0]["once"]["cumle"] == 2 and satirlar[0]["sonra"]["cumle"] == 2 and "insan" not in satirlar[0]
    assert pilot.olcumler(METINLER, oku("sade.jsonl"), oku("clef.jsonl"), [], 0.95)[0]["clef"] == "hayir"  # eşik yükselince 0,9 evet sayılmaz
    yalniz_korunum = [s for s in oku("clef.jsonl") if s["yon"] == "korunum"]  # ekleme yönü henüz ölçülmemişse
    eksik = pilot.olcumler(METINLER, oku("sade.jsonl"), yalniz_korunum, [], 0.5)
    assert eksik[1]["korunan"] == 2 and "desteksiz" not in eksik[1] and "clef" not in eksik[1]
    assert any("korunum 4, ekleme 0 metinde" in satir for satir in pilot.ozet(eksik, oku("sade.jsonl"), yalniz_korunum))
    kod, metin = calistir(pilot, ["rapor", "--metinler", str(metinler), "--cikti", str(tmp / "bos")])
    assert isinstance(kod, str) and "Sadeleştirilmiş metin yok" in kod
    print("6 geçti: rapor sayımları ve insan-Clef uyumu elle hesaplanan değerlerle aynı")

server.shutdown()
