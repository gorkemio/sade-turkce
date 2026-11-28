#!/usr/bin/env python3
"""Bütün sınamaları sırayla çalıştırır. Hiçbiri EVREN'e ya da Anahtar Zinciri'ne dokunmaz.

    python3 tests/run_all.py

Gönderim sınamaları 127.0.0.1'de açılan sahte bir sunucuya karşı çalışır.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def main() -> int:
    failed = []
    paths = sorted(HERE.glob("test_*.py"))
    for path in paths:
        print(f"--- {path.name}", flush=True)
        if subprocess.run([sys.executable, str(path)], cwd=ROOT).returncode != 0:
            failed.append(path.name)
    print()
    if failed:
        print(f"{len(failed)} sınama başarısız: {', '.join(failed)}")
        return 1
    print(f"{len(paths)} sınama dosyasının hepsi geçti.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
