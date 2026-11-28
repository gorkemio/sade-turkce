"""İstemciyi EVREN yerine 127.0.0.1'deki sahte bir sunucuya karşı sınar. Anahtar Zinciri'ne dokunmaz."""

import contextlib
import io
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import evren  # noqa: E402

STATE = {"mode": "ok", "calls": [], "fail_first": 0, "drop_first": 0, "active": 0, "peak": 0}
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, status, payload, headers=None, raw=None):
        data = raw if raw is not None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        STATE["calls"].append({"path": self.path, "auth": self.headers.get("Authorization"), "body": None})
        if self.path == "/v1/models":
            return self._send(200, {"object": "list", "data": [{"id": "glm-5.3"}] + ([{"id": "clef"}] if STATE["mode"] != "clefsiz" else [])})
        if self.path == "/v1/terms/status":
            return self._send(200, {"accepted": True, "current_version": 3})
        return self._send(200, {"concurrency_limit": 8, "daily_remaining_tokens": 14000000, "remaining_cr": "1050.0", "held_cr": "0"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode("utf-8"))
        with LOCK:
            STATE["calls"].append({"path": self.path, "auth": self.headers.get("Authorization"), "body": body})
            STATE["active"] += 1
            STATE["peak"] = max(STATE["peak"], STATE["active"])
        try:
            if STATE["drop_first"] > 0:
                # Yanıt yazmadan bağlantıyı kapat: istemci bunu bağlantı kopması olarak görür.
                STATE["drop_first"] -= 1
                self.close_connection = True
                return None
            if STATE["mode"] == "terms":
                return self._send(403, {"error": {"message": "şartlar", "code": "terms_not_accepted"}})
            if STATE["mode"] == "html500":
                return self._send(500, None, raw=b"<html>oops</html>")
            if STATE["fail_first"] > 0:
                STATE["fail_first"] -= 1
                return self._send(429, {"error": {"message": "yavaş", "code": "rate_limit_exceeded"}}, {"Retry-After": "1"})
            time.sleep(0.02)
            return self._send(200, {"yanki": body, "usage": {"input_tokens": 7, "evren": {"credits_remaining_cr": "1050.0", "credits_charged_cr": "0.0"}}})
        finally:
            with LOCK:
                STATE["active"] -= 1


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # varsayılan 5; eşzamanlı istemciler reddedilmesin


server = Server(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
evren.API_BASE = f"http://127.0.0.1:{server.server_port}/v1"
URL = f"{evren.API_BASE}/chat/completions"
KEY = "evren_llm_sahte"


def hata(fn, *args, **kwargs):
    """Çağrının SystemExit iletisini döndürür; çıkış olmazsa None."""
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            fn(*args, **kwargs)
        except SystemExit as exc:
            return str(exc.code)
    return None


# A: 429 sonrası yeniden deneme, UTF-8 gövde, kimlik başlığı
STATE.update(mode="ok", calls=[], fail_first=1)
with contextlib.redirect_stderr(io.StringIO()):
    yanit = evren.post_json(URL, {"metin": "çğıöşü İĞ"}, KEY)
assert len(STATE["calls"]) == 2 and yanit["yanki"] == {"metin": "çğıöşü İĞ"}
assert STATE["calls"][-1]["auth"] == "Bearer evren_llm_sahte" and STATE["calls"][-1]["path"] == "/v1/chat/completions"
print("A geçti: 429 sonrası yeniden deneme, UTF-8 gövde")

# B: kullanım şartları kabul edilmemişse durur, şartları kendisi kabul etmez
STATE.update(mode="terms", calls=[], fail_first=0)
ileti = hata(evren.post_json, URL, {}, KEY)
assert ileti and "Kullanım şartları" in ileti and len(STATE["calls"]) == 1, ileti
print("B geçti: terms_not_accepted açık iletiyle duruyor")

# C: JSON olmayan hata gövdesi
STATE.update(mode="html500", calls=[])
ileti = hata(evren.post_json, URL, {}, KEY)
assert ileti and ileti.startswith("HTTP 500"), ileti
print("C geçti: JSON olmayan 500 yanıtı okunaklı hatayla bitiyor")

# D: bağlantı bir kez koparsa yeniden denenir; sürekli koparsa sınırlı denemeden sonra durur
STATE.update(mode="ok", calls=[], drop_first=1)
assert evren.post_json(URL, {"a": 1}, KEY)["yanki"] == {"a": 1} and len(STATE["calls"]) == 2
STATE.update(calls=[], drop_first=99)
ileti = hata(evren.post_json, URL, {}, KEY)
assert ileti and ileti.startswith("Bağlantı kurulamadı") and len(STATE["calls"]) == evren.CONNECTION_RETRIES + 1, ileti
STATE.update(drop_first=0)
print("D geçti: kopan bağlantı yeniden deneniyor, süren kopmada duruyor")

# E: paralel gönderimde her yanıt kendi isteğiyle eşleşir, eşzamanlılık üst sınırı aşılmaz
STATE.update(calls=[], peak=0)
istekler = [(URL, {"sira": i}, f"etiket{i}") for i in range(40)]
sonuclar = list(evren.send_all(istekler, KEY, workers=50))
assert sorted(yanit["yanki"]["sira"] for _, yanit, _ in sonuclar) == list(range(40))
assert all(istek[1] == yanit["yanki"] and istek[2] == f"etiket{yanit['yanki']['sira']}" for istek, yanit, _ in sonuclar), "yanıt başka istekle eşleşti"
assert all(isinstance(saniye, float) for _, _, saniye in sonuclar)
assert 2 <= STATE["peak"] <= evren.MAX_WORKERS, STATE["peak"]
sirali = list(evren.send_all(istekler, KEY, workers=5, ordered=True))
assert [yanit["yanki"]["sira"] for _, yanit, _ in sirali] == list(range(40)), "sıra bozuldu"
assert [yanit["yanki"]["sira"] for _, yanit, _ in evren.send_all(istekler[:3], KEY, workers=1)] == [0, 1, 2]
print(f"E geçti: 40 istek en çok {STATE['peak']} eşzamanlı gitti, yanıtlar isteklerle eşleşti, ordered=True sırayı korudu")

# E2: bir istek kalıcı hatayla biterse sırada bekleyenler gönderilmez
STATE.update(mode="html500", calls=[])
ileti = hata(lambda: list(evren.send_all(istekler, KEY, workers=2)))
assert ileti and ileti.startswith("HTTP 500") and len(STATE["calls"]) < 10, (ileti, len(STATE["calls"]))
print(f"E2 geçti: kalıcı hatada çalıştırma {len(STATE['calls'])} istekten sonra durdu")
time.sleep(0.3)  # o anda yolda olan son istekler sunucuya ulaşsın; sonraki adımların sayımına karışmasın
STATE.update(mode="ok")

# F: anahtara benzemeyen değer hiçbir yere gönderilmez ve yazdırılmaz
STATE.update(calls=[])
assert evren.clean_key("\x1b[200~evren_llm_abc123\x1b[201~\r\n") == "evren_llm_abc123"
for yanlis in ("merhaba-OZEL", "xevren_llm_OZEL", "evren_plt_OZEL", "evren_llm_", "evren_******OZEL "):
    ileti = hata(evren.clean_key, yanlis)
    assert ileti and "Hiçbir şey gönderilmedi" in ileti and "OZEL" not in ileti, ileti
os.environ["EVREN_API_KEY"] = "bambaska bir pano metni"
ileti = hata(evren.find_key)
assert ileti and "Hiçbir şey gönderilmedi" in ileti and "bambaska" not in ileti and STATE["calls"] == []
print("F geçti: anahtara benzemeyen değer gönderilmiyor ve yazdırılmıyor")

# G: anahtar sırası: ortam değişkeni, sonra Anahtar Zinciri (taklit); ikisi de yoksa ve terminal yoksa durur
evren.key_from_keychain = lambda service=evren.KEYCHAIN_SERVICE: "evren_llm_zincir\n"
os.environ["EVREN_API_KEY"] = "evren_llm_ortam"
assert evren.find_key() == "evren_llm_ortam"
del os.environ["EVREN_API_KEY"]
assert evren.find_key() == "evren_llm_zincir"
evren.key_from_keychain = lambda service=evren.KEYCHAIN_SERVICE: ""
ileti = hata(evren.find_key)
assert ileti and "terminal yok" in ileti and "--save-key" in ileti, ileti
print("G geçti: anahtar sırası ve anahtar yokken açık ileti")

# H: --save-key akışı: yanlış değer reddedilir, doğru anahtar temizlenip kaydedilir, değer yazdırılmaz


class FakeTty:
    def isatty(self):
        return True


def kaydet(yanitlar, sonuc=True):
    yanitlar, saklanan = list(yanitlar), []
    evren.getpass.getpass = lambda prompt="": yanitlar.pop(0)
    evren.store_in_keychain = lambda key, service=evren.KEYCHAIN_SERVICE: (saklanan.append((key, service)), sonuc)[1]
    gercek, cikti = sys.stdin, io.StringIO()
    sys.stdin = FakeTty()
    try:
        with contextlib.redirect_stdout(cikti):
            try:
                kod = evren.main(["--save-key"])
            except SystemExit as exc:
                kod = exc.code
    finally:
        sys.stdin = gercek
    return kod, cikti.getvalue(), saklanan


kod, metin, saklanan = kaydet(["gizli-OZEL", "\x1b[200~evren_llm_abc123\x1b[201~"])
assert kod == 0 and saklanan == [("evren_llm_abc123", "evren-sade-turkce-key")], (kod, saklanan)
assert metin.count("kaydedilmedi") == 1 and "OZEL" not in metin and "evren_llm_abc123" not in metin and "kaydedildi" in metin, metin
kod, metin, saklanan = kaydet(["a-OZEL", "evren_plt_OZEL", "evren_******OZEL "])
assert isinstance(kod, str) and "hiçbir şey kaydedilmedi" in kod and saklanan == [] and "OZEL" not in metin + kod
kod, metin, saklanan = kaydet(["evren_llm_abc123"], sonuc=False)
assert isinstance(kod, str) and "yazılamadı" in kod and "evren_llm_abc123" not in kod
print("H geçti: --save-key yanlış değeri reddediyor, anahtarı yazdırmadan kaydediyor")

# I: --denetle modelleri, şartları ve kotayı yazar; bakiyeyi yazmaz; eksik modelde uyarır
os.environ["EVREN_API_KEY"] = KEY
for mod, beklenen_kod, beklenen in (("ok", 0, "clef: bu anahtarla görünüyor"), ("clefsiz", 1, "clef: bu anahtarın model listesinde YOK")):
    STATE.update(mode=mod, calls=[])
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        kod = evren.main(["--denetle"])
    metin = cikti.getvalue()
    assert kod == beklenen_kod and beklenen in metin and "glm-5.3: bu anahtarla görünüyor" in metin, (kod, metin)
    assert "kabul edilmiş" in metin and "Eşzamanlı istek sınırı: 8" in metin and "1050" not in metin, metin
    assert [c["path"] for c in STATE["calls"]] == ["/v1/models", "/v1/terms/status", "/v1/quota"]
print("I geçti: --denetle token harcamadan erişimi yazıyor, bakiyeyi yazmıyor")

# J: ham yanıttan bakiye silinir
temiz = evren.without_balance({"usage": {"input_tokens": 5, "evren": {"credits_remaining_cr": "9.0", "credits_charged_cr": "0.1"}}})
assert temiz["usage"] == {"input_tokens": 5, "evren": {"credits_charged_cr": "0.1"}}
assert evren.without_balance({"choices": []}) == {"choices": []}
print("J geçti: ham yanıttan bakiye siliniyor")

server.shutdown()
