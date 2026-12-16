"""pytest eklentisi: her testte _classify'a giren girdilerden yol imzasını kaydeder.

Kodu değiştirmez; decision_engine._classify'ı sarmalayıp girdilerden
karar düğümlerinin İLK değerlendirmedeki sonuçlarını hesaplar.
P2: ilk otobüs tamamen kesik mi (küme kavrayıcısındaki filtre)
P3: len(fleet.buses) > 1
P4: tüm otobüsler tamamen kesik mi (P3 doğruysa değerlendirilir)
P6: ilk otobüs fully_down içinde mi (P2 ile aynı değer)
P7: down.get(ilk otobüs) doğru mu (P6 yanlışsa değerlendirilir)
P9: ilk sensör down[ilk otobüs] içinde mi (P7 doğruysa değerlendirilir)

Yol kimlikleri (Y1, Y3, Y4, Y5, Y8, Y10) docs/faz4_test_raporu.md içindeki
temel yol tablosuyla aynıdır. Bu bir test dosyası değil, ölçüm aracıdır.

Kullanım (proje kökünden, Git Bash):
    PYTHONPATH=scripts PATH_TRACE_OUT=docs/olcumler/asama3_yol_izleme_mevcut.json \\
        .venv/Scripts/python -m pytest tests/test_engine.py tests/test_parser.py \\
        tests/test_api.py -p no:cacheprovider -p path_trace_plugin -q
PowerShell'de önce:  $env:PYTHONPATH="scripts"; $env:PATH_TRACE_OUT="..."
"""

import json
import os
from collections import defaultdict

import pytest

RESULTS = defaultdict(set)
_current = {"test": None}


def _signature(down, fleet):
    b0 = fleet.buses[0]
    all_s = set(fleet.sensors)
    fully = {b for b in fleet.buses if down.get(b, set()) >= all_s}
    p2 = down.get(b0, set()) >= all_s
    p3 = len(fleet.buses) > 1
    p4 = (len(fully) == len(fleet.buses)) if p3 else None
    if p4:
        return "Y5"  # istasyon dönüşü
    p6 = b0 in fully
    p7 = bool(down.get(b0)) if not p6 else None
    p9 = (fleet.sensors[0] in down[b0]) if p7 else None
    vector = (p2, p3, p7, p9)
    table = {
        (False, True, True, True): "Y1",   # temel yol
        (True, True, None, None): "Y3",    # P2/P6 çevrildi: ilk otobüs tamamen kesik
        (False, False, True, True): "Y4",  # P3 çevrildi: tek otobüslü filo
        (False, True, False, None): "Y8",  # P7 çevrildi: ilk otobüs sağlam
        (False, True, True, False): "Y10",  # P9 çevrildi: ilk sensör sağlam
    }
    return table.get(vector, f"diger{vector}")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    _current["test"] = item.nodeid
    yield
    _current["test"] = None


def pytest_configure(config):
    import src.decision_engine as de
    original = de._classify

    def traced(down, fleet, start, end):
        if _current["test"]:
            RESULTS[_signature(down, fleet)].add(_current["test"])
        return original(down, fleet, start, end)

    de._classify = traced


def pytest_unconfigure(config):
    out = os.environ.get("PATH_TRACE_OUT", "path_trace.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({k: sorted(v) for k, v in sorted(RESULTS.items())}, fh,
                  ensure_ascii=False, indent=1)
