"""Ayraç seçimi mutantlarının (130, 136, 138) gözlenebilirliğini rastgele girdilerle sınar.

Faz 4, Aşama 4. Mutant 136 ve 138'in eşdeğer olup olmadığını anlamak için
yazıldı: her mutant _detect_delimiter'ın bir kopyası olarak tanımlanır,
parse_csv aynı rastgele girdiyle orijinal ve mutant ayraç seçicisiyle
çalıştırılır, sonuçlar (kayıtlar ya da hata mesajları) karşılaştırılır.
Farklı sonuç veren tek bir girdi bile mutantın eşdeğer OLMADIĞINI kanıtlar.

src/ değiştirilmez; yalnızca çalışma sırasında fonksiyon geçici olarak değiştirilir.
Tohum sabit olduğundan çıktı tekrarlanabilir.

Çalıştırma (proje kökünden):
    .venv/Scripts/python scripts/fuzz_delim.py
"""

import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import src.parser as p  # noqa: E402
from src.parser import CsvFormatError, Fleet  # noqa: E402

N = 200_000
SEED = 1

original = p._detect_delimiter


def mutant_130(text):
    first = text.split("XX\nXX", 1)[0]
    return ";" if ";" in first and "," not in first else ","


def mutant_136(text):
    first = text.split("\n", 1)[0]
    return ";" if ";" in first and "XX,XX" not in first else ","


def mutant_138(text):
    first = text.split("\n", 1)[0]
    return ";" if ";" in first or "," not in first else ","


MUTANTS = (("130", mutant_130), ("136", mutant_136), ("138", mutant_138))
FLEET = Fleet(("B1", "B2", "B3"), ("S1", "S2", "S3"))
PIECES = ["otobus", "sensor", "baslangic", "bitis", "B1", "S1", "00:00:02", "00:00:09",
          ";", ",", " ", '"', "", "x", "\n"]
HEADERS = ["otobus,sensor,baslangic,bitis", "otobus;sensor;baslangic;bitis"]
BODY_ROWS = ["B1,S1,00:00:02,00:00:09", "B1;S1;00:00:02;00:00:09", "B1;S1;00:00:02;00:00:09,5"]


def outcome(text, detector):
    p._detect_delimiter = detector
    try:
        return ("ok", tuple(p.parse_csv(text, FLEET)))
    except CsvFormatError as exc:
        return ("err", tuple(str(e) for e in exc.errors), exc.total)
    finally:
        p._detect_delimiter = original


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    rng = random.Random(SEED)

    def rand_line(max_pieces):
        return "".join(rng.choice(PIECES) for _ in range(rng.randint(0, max_pieces)))

    diff = {name: 0 for name, _ in MUTANTS}
    examples = {}
    for _ in range(N):
        if rng.random() < 0.7:
            first = rand_line(8)
        else:
            first = rng.choice(HEADERS) + rand_line(2)
        body = "\n".join(rng.choice([rand_line(10)] + BODY_ROWS)
                         for _ in range(rng.randint(0, 3)))
        text = first + "\n" + body + "\n"
        base = outcome(text, original)
        for name, detector in MUTANTS:
            if outcome(text, detector) != base:
                diff[name] += 1
                examples.setdefault(name, text)

    print(f"{N} rastgele girdi (tohum {SEED}); orijinalden farklı sonuç veren girdi sayısı:")
    for name, count in diff.items():
        print(f"  mutant {name}: {count}")
    for name, text in sorted(examples.items()):
        print(f"  mutant {name} örnek girdi: {text!r}")


if __name__ == "__main__":
    main()
