#!/usr/bin/env python3
"""EVREN LLM API istemcisi: anahtar yönetimi, yeniden denemeli ve paralel gönderim.

Anahtar sırayla şuralarda aranır: EVREN_API_KEY ortam değişkeni, macOS Anahtar
Zinciri'ndeki "evren-sade-turkce-key" kaydı, son olarak gizli giriş istemi.
Anahtara benzemeyen bir değer hiçbir yere gönderilmez ve ekrana yazılmaz.

    python3 evren.py --save-key   # anahtarı gizli girişle alır, Anahtar Zinciri'ne kaydeder
    python3 evren.py --denetle    # anahtarın modelleri görüp görmediğini sorar; token harcamaz

Anahtar bu projede glm-5.3 ve clef modellerine açık olmalıdır.
Yalnızca standart kütüphaneyi kullanır.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import getpass
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

API_BASE = "https://evren-llmapi.ssyz.org.tr/v1"
MAX_RETRIES = 120  # glm-5.3 yoğunken "kapasite doldu" (503) yanıtı dakikalarca sürebiliyor
CONNECTION_RETRIES = 2  # bağlantı kopmasında yeniden deneme sayısı
MAX_WORKERS = 8  # hesap başına eşzamanlı istek sınırını aşmamak için
KEY_PATTERN = re.compile(r"evren_llm_[\x21-\x7e]+")
BRACKETED_PASTE = re.compile(r"\x1b\[20[01]~")  # bazı terminaller yapıştırılan metni bu işaretlerle sarar
KEYCHAIN_SERVICE = "evren-sade-turkce-key"
MODELLER = ("glm-5.3", "clef")


def key_from_keychain(service: str = KEYCHAIN_SERVICE) -> str:
    """macOS Anahtar Zinciri'ndeki kaydı döndürür; kayıt ya da araç yoksa boş döner."""
    try:
        result = subprocess.run(
            ["security", "find-generic-password", "-s", service, "-w"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def normalize_key(raw: str) -> str | None:
    """Yapıştırma artıklarını ayıklar; sonuç EVREN LLM anahtarına benzemiyorsa None döner."""
    key = BRACKETED_PASTE.sub("", raw)
    key = "".join(ch for ch in key if "!" <= ch <= "~")
    return key if KEY_PATTERN.fullmatch(key) else None


def describe_rejected(raw: str) -> str:
    """Reddedilen değeri, kendisini yazdırmadan tarif eder."""
    contains = "içinde geçiyor" if "evren_llm_" in raw else "geçmiyor"
    return f"{len(raw)} karakter, evren_llm_ {contains}"


def clean_key(raw: str) -> str:
    """Anahtarı gönderime hazırlar; değer anahtara benzemiyorsa hiçbir şey göndermeden çıkar."""
    key = normalize_key(raw)
    if key is None:
        raise SystemExit(
            f"Girilen değer bir EVREN LLM anahtarına benzemiyor ({describe_rejected(raw)}). Hiçbir şey gönderilmedi."
        )
    return key


def store_in_keychain(key: str, service: str = KEYCHAIN_SERVICE) -> bool:
    """Anahtarı macOS Anahtar Zinciri'ne yazar ve geri okuyarak doğrular.

    Anahtar komut satırı argümanı olarak değil standart girdiden verilir; böylece
    süreç listesinde görünmez. Tırnak ya da boşluk içeren değerler bu yolla
    güvenle aktarılamadığı için reddedilir.
    """
    account = getpass.getuser()
    if re.search(r"[\s'\"\\]", key + account + service):
        return False
    command = f"add-generic-password -a {account} -s {service} -U -w {key}\n"
    try:
        subprocess.run(["security", "-i"], input=command, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return False
    return key_from_keychain(service) == key


def save_key(service: str = KEYCHAIN_SERVICE) -> int:
    """Anahtarı gizli girişle alır, biçimini denetler ve Anahtar Zinciri'ne kaydeder."""
    if not sys.stdin.isatty():
        raise SystemExit("Anahtarı soracak bir terminal yok. Bu komutu kendi terminalinde çalıştır.")
    print("EVREN'deki anahtar penceresinde 'Panoya kopyala' simgesine bas (metni elle seçme; maskeli hali kopyalanır).")
    for _ in range(3):
        raw = getpass.getpass("Şimdi buraya yapıştır ve Enter'a bas (yapıştırdığın ekranda görünmez, bu normal): ")
        key = normalize_key(raw)
        if key is None:
            print(
                f"Bu değer bir EVREN LLM anahtarına benzemiyor ({describe_rejected(raw)}); kaydedilmedi. "
                "Tarayıcıdaki 'Panoya kopyala' simgesine basıp yeniden dene."
            )
            continue
        if not store_in_keychain(key, service):
            raise SystemExit("Anahtar geçerli ama Anahtar Zinciri'ne yazılamadı.")
        print(f"Tamam: anahtar Anahtar Zinciri'ne '{service}' adıyla kaydedildi. Anahtar hiçbir yere gönderilmedi.")
        return 0
    raise SystemExit("Üç denemede de geçerli bir anahtar girilmedi; hiçbir şey kaydedilmedi.")


def find_key(service: str = KEYCHAIN_SERVICE) -> str:
    """Anahtarı ortam değişkeni, Anahtar Zinciri ve gizli giriş sırasıyla arar; biçimini denetler."""
    raw = os.environ.get("EVREN_API_KEY", "")
    if not raw.strip():
        raw = key_from_keychain(service)
    if not raw.strip():
        if not sys.stdin.isatty():
            raise SystemExit(
                "Anahtar ortam değişkeninde ya da Anahtar Zinciri'nde yok ve soracak bir terminal yok. "
                "Önce kendi terminalinde 'python3 evren.py --save-key' çalıştır."
            )
        raw = getpass.getpass("EVREN anahtarını yapıştır ve Enter'a bas (ekranda görünmez): ")
    return clean_key(raw)


def _request(url: str, key: str, body: dict | None, timeout: int) -> dict:
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    for attempt in range(MAX_RETRIES + 1):
        request = urllib.request.Request(url, data=data, headers=headers, method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            error = _read_error(exc)
            if error.get("code") == "terms_not_accepted":
                raise SystemExit(
                    "Kullanım şartları henüz kabul edilmemiş. Metni okuyup kendin onaylaman gerekiyor "
                    "(Test Alanı'ndaki anahtar kutusu ya da /v1/terms uçları); betik bunu senin yerine yapmaz."
                )
            if exc.code in (429, 503) and attempt < MAX_RETRIES:
                wait = _retry_after(exc)
                print(f"HTTP {exc.code} ({error.get('code')}); {wait} sn sonra yeniden denenecek.", file=sys.stderr)
                time.sleep(wait)
                continue
            raise SystemExit(f"HTTP {exc.code} {error.get('code') or ''}: {error.get('message') or 'yanıt gövdesi okunamadı'}")
        except OSError as exc:
            # Geçici bir kopma uzun bir çalıştırmayı düşürmesin; kalıcı hatada da çabuk vazgeçilsin.
            if attempt < CONNECTION_RETRIES:
                time.sleep(attempt + 1)
                continue
            raise SystemExit(f"Bağlantı kurulamadı: {getattr(exc, 'reason', exc)}")
    raise SystemExit("Yeniden deneme hakkı doldu.")


def post_json(url: str, body: dict, key: str, timeout: int = 60) -> dict:
    """Gövdeyi gönderir; hız sınırında (429, 503) ve bağlantı kopmasında yeniden dener."""
    return _request(url, key, body, timeout)


def get_json(url: str, key: str, timeout: int = 30) -> dict:
    return _request(url, key, None, timeout)


def _read_error(exc: urllib.error.HTTPError) -> dict:
    try:
        payload = json.loads(exc.read().decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return {}
    error = payload.get("error") if isinstance(payload, dict) else None
    return error if isinstance(error, dict) else {}


def _retry_after(exc: urllib.error.HTTPError) -> int:
    try:
        return max(1, min(60, int(exc.headers.get("Retry-After", "5"))))
    except ValueError:
        return 5


def send_all(requests: list[tuple[str, dict, object]], key: str, workers: int, timeout: int = 60, ordered: bool = False):
    """İstekleri en çok `workers` tanesi aynı anda olacak şekilde gönderir.

    Her istek (adres, gövde, etiket) üçlüsüdür. Sonuçları (istek, yanıt, saniye)
    olarak üretir: varsayılan olarak bitiş sırasıyla, ordered=True ise gönderim
    sırasıyla. Yanıtlar geldikçe üretildiği için uzun bir çalıştırma yarıda
    kesilse de o ana kadarki yanıtlar yazılmış olur.
    """

    def one(request: tuple[str, dict, object]) -> tuple[tuple[str, dict, object], dict, float]:
        started = time.monotonic()
        return request, post_json(request[0], request[1], key, timeout), time.monotonic() - started

    workers = max(1, min(MAX_WORKERS, workers))
    if workers == 1 or len(requests) == 1:
        yield from map(one, requests)
        return
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=workers)
    try:
        futures = [pool.submit(one, request) for request in requests]
        for future in futures if ordered else concurrent.futures.as_completed(futures):
            yield future.result()
    finally:
        # Hata ya da kesinti olursa sırada bekleyen istekler gönderilmesin.
        pool.shutdown(wait=False, cancel_futures=True)


def without_balance(response: dict) -> dict:
    """Yanıttaki hesap bakiyesini siler; ham yanıt dosyaları paylaşılabilir kalsın diye."""
    usage = response.get("usage") if isinstance(response, dict) else None
    evren = usage.get("evren") if isinstance(usage, dict) else None
    if isinstance(evren, dict):
        evren.pop("credits_remaining_cr", None)
    return response


def denetle(key: str) -> int:
    """Anahtarın modelleri görüp görmediğini, şartların durumunu ve kotayı yazar. Bakiyeyi yazmaz."""
    liste = get_json(f"{API_BASE}/models", key)
    kayitlar = liste.get("data") if isinstance(liste.get("data"), list) else []
    gorunen = {m.get("id"): m for m in kayitlar if isinstance(m, dict)}
    eksik = 0
    for ad in MODELLER:
        if ad in gorunen:
            yetenek = gorunen[ad].get("capabilities")
            acik = sorted(k for k, v in yetenek.items() if v is True) if isinstance(yetenek, dict) else []
            print(f"{ad}: bu anahtarla görünüyor." + (f" Kabul ettiği ek parametreler: {', '.join(acik)}." if acik else ""))
        else:
            eksik += 1
            print(f"{ad}: bu anahtarın model listesinde YOK. Anahtarı oluştururken bu modeli de seçmen gerekiyor.")
    sartlar = get_json(f"{API_BASE}/terms/status", key)
    print("Kullanım şartları: " + ("kabul edilmiş." if sartlar.get("accepted") else "KABUL EDİLMEMİŞ; çağrı yapılamaz."))
    kota = get_json(f"{API_BASE}/quota", key)
    print(f"Eşzamanlı istek sınırı: {kota.get('concurrency_limit', 'bilinmiyor')}; bugün kalan token: {kota.get('daily_remaining_tokens', 'bilinmiyor')}")
    return 1 if eksik or not sartlar.get("accepted") else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="EVREN anahtarını kaydeder ya da denetler.")
    parser.add_argument("--save-key", action="store_true", help="Anahtarı gizli girişle alıp macOS Anahtar Zinciri'ne kaydet")
    parser.add_argument("--denetle", action="store_true", help="Anahtarın modelleri görüp görmediğini ve kotayı sor (token harcamaz)")
    parser.add_argument("--anahtar-kaydi", default=KEYCHAIN_SERVICE, help="Anahtar Zinciri'ndeki kaydın adı")
    args = parser.parse_args(argv)
    if args.save_key:
        return save_key(args.anahtar_kaydi)
    if args.denetle:
        return denetle(find_key(args.anahtar_kaydi))
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
