"""Telemetry Sentinel performans ölçümü (Faz 4).

1.000, 10.000 ve 50.000 satırlık sentetik CSV üretir; analiz süresini
(parse_csv + analyze) ve tracemalloc ile tepe bellek kullanımını ölçer.
Her boyut 5 kez çalıştırılır ve ortalaması alınır.

Süre ve bellek ayrı turlarda ölçülür, çünkü tracemalloc açıkken kod
belirgin biçimde yavaşlar ve süre ölçümünü bozar.

Çalıştırma (proje kökünden):
    .venv/Scripts/python scripts/perf_check.py        (Windows)
    .venv/bin/python scripts/perf_check.py            (Linux/macOS)
"""

import platform
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.decision_engine import analyze  # noqa: E402
from src.parser import format_time, load_fleet, parse_csv  # noqa: E402

SIZES = (1_000, 10_000, 50_000)
REPEATS = 5
SEED = 42
DAY_SECONDS = 24 * 3600


def synthetic_csv(row_count, fleet, seed=SEED):
    """Geçerli (aynı sensörde çakışmayan) rastgele kesinti kayıtları üretir."""
    rng = random.Random(seed)
    cursor = {}
    lines = ["otobus,sensor,baslangic,bitis"]
    for _ in range(row_count):
        bus = rng.choice(fleet.buses)
        sensor = rng.choice(fleet.sensors)
        start = cursor.get((bus, sensor), 0) + rng.randint(0, 5)
        end = start + rng.randint(1, 10)
        if end >= DAY_SECONDS:
            raise ValueError("Üretilen veri tek güne sığmadı; filo büyütülmeli.")
        cursor[(bus, sensor)] = end
        lines.append(f"{bus},{sensor},{format_time(start)},{format_time(end)}")
    return "\n".join(lines) + "\n"


def run_once(text, fleet):
    outages = parse_csv(text, fleet)
    return analyze(outages, fleet)


def measure_time(text, fleet):
    started = time.perf_counter()
    findings = run_once(text, fleet)
    return time.perf_counter() - started, len(findings)


def measure_peak_memory(text, fleet):
    tracemalloc.start()
    try:
        run_once(text, fleet)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows konsolunda Türkçe karakterler
    fleet = load_fleet(ROOT / "filo.json")
    print(f"Python {platform.python_version()} | {platform.platform()}")
    print(f"Filo: {len(fleet.buses)} otobüs x {len(fleet.sensors)} sensör | "
          f"tekrar: {REPEATS} | tohum: {SEED}")
    print()
    header = (f"{'Satır':>7} | {'Ort. süre (ms)':>14} | {'Std (ms)':>9} | "
              f"{'Min (ms)':>9} | {'Maks (ms)':>9} | {'Ort. tepe bellek (MiB)':>22} | "
              f"{'Karar sayısı':>12}")
    print(header)
    print("-" * len(header))
    for size in SIZES:
        text = synthetic_csv(size, fleet)
        run_once(text, fleet)  # ısınma turu, ölçüme dahil değil

        times, finding_counts = [], set()
        for _ in range(REPEATS):
            elapsed, count = measure_time(text, fleet)
            times.append(elapsed * 1000)
            finding_counts.add(count)

        peaks = [measure_peak_memory(text, fleet) / (1024 * 1024) for _ in range(REPEATS)]

        print(f"{size:>7} | {statistics.mean(times):>14.2f} | {statistics.stdev(times):>9.2f} | "
              f"{min(times):>9.2f} | {max(times):>9.2f} | {statistics.mean(peaks):>22.2f} | "
              f"{','.join(map(str, sorted(finding_counts))):>12}")


if __name__ == "__main__":
    main()
