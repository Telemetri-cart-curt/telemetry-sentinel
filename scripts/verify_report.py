"""docs/faz4_test_raporu.md içindeki sayıları docs/olcumler/ ham çıktılarıyla karşılaştırır.

Her kontrol iki koşulu birlikte arar:
  1. değer raporda yazılı mı (rapor metninde aranır),
  2. aynı değer ham çıktıda var mı (dosyada aranır ya da mutmut veritabanından hesaplanır).
Bir kontrol ancak ikisi de sağlanırsa "UYUŞUYOR" sayılır.

Çalıştırma (proje kökünden):
    .venv/Scripts/python scripts/verify_report.py
Çıkış kodu: tüm kontroller uyuşursa 0, aksi halde 1.
"""

import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "docs" / "olcumler"
REPORT = (ROOT / "docs" / "faz4_test_raporu.md").read_text(encoding="utf-8")
RESULTS = []


def raw(name):
    return (D / name).read_text(encoding="utf-8", errors="replace")


def check(label, report_parts, raw_ok, source):
    """report_parts: raporda geçmesi gereken metinler; raw_ok: ham çıktı koşulu."""
    missing = [part for part in report_parts if part not in REPORT]
    ok = not missing and bool(raw_ok)
    note = source if not missing else f"{source} | RAPORDA YOK: {missing}"
    RESULTS.append((ok, label, note))


def tr(value):
    """2 ondalıklı sayıyı Türkçe biçime çevirir: 83.98 -> 83,98."""
    return f"{value:.2f}".replace(".", ",")


def section_1_2():
    a1v, a1c, a1r = raw("asama1_pytest_v.txt"), raw("asama1_coverage.txt"), raw("asama1_radon.txt")
    check("Python 3.14.4, pytest 9.2.0", ["Python 3.14.4 (`.venv`), pytest 9.2.0"],
          "Python 3.14.4, pytest-9.2.0" in a1v, "asama1_pytest_v.txt")
    check("Faz 4 öncesi 83 test geçti", ["| 83 geçti |"], "83 passed" in a1v, "asama1_pytest_v.txt")
    check("src 196 satır, 74 dal, %100", ["%100 / %100 (196 satır, 74 dal)"],
          re.search(r"TOTAL\s+196\s+0\s+74\s+0\s+100%", a1c), "asama1_coverage.txt")
    check("flake8 0 bulgu", ["| flake8 (`src tests main.py`) | 0 bulgu | 0 bulgu |"],
          "flake8 exit=0" in raw("asama1_flake8.txt"), "asama1_flake8.txt")
    check("radon src ortalaması 3,33", ["src geneli 3,33"], "3.3333" in a1r, "asama1_radon.txt")
    check("MI decision_engine 57,29", ["decision_engine 57,29 (A)"], "A (57.29)" in a1r,
          "asama1_radon.txt")
    check("MI parser 51,58", ["parser 51,58 (A)"], "A (51.58)" in a1r, "asama1_radon.txt")
    check("main.py önce %94 (48–50, 68–69)", ["%94 (48–50 ve 68–69. satırlar kapsanmıyor)"],
          re.search(r"main.py\s+58\s+4\s+6\s+0\s+94%\s+48-50, 68-69",
                    raw("asama1_coverage_src_main.txt")), "asama1_coverage_src_main.txt")
    mod = raw("asama1_radon_modul_ortalama.txt")
    check("modül ortalamaları 3,89 / 3,06 / 2,71",
          ["decision_engine 3,89; parser 3,06; src geneli 3,33; main.py 2,71"],
          all(s in mod for s in ("3.8888", "3.0555", "2.7142")), "asama1_radon_modul_ortalama.txt")

    a2m, a2b = raw("asama2_coverage_src_main.txt"), raw("asama2_coverage_yalniz_blackbox.txt")
    check("kara kutu 34 test geçti", ["`tests/test_blackbox.py` (34 test)"],
          "34 passed" in raw("asama2_blackbox_v.txt"), "asama2_blackbox_v.txt")
    check("main.py sonra %97 (68–69)", ["%97 (68–69. satırlar kapsanmıyor)"],
          re.search(r"main.py\s+58\s+2\s+6\s+0\s+97%\s+68-69", a2m), "asama2_coverage_src_main.txt")
    bb = "decision_engine %100, parser %89, main %83"
    check("yalnız kara kutu: decision_engine %100", [bb],
          re.search(r"decision_engine.py\s+78\s+0\s+30\s+0\s+100%", a2b),
          "asama2_coverage_yalniz_blackbox.txt")
    check("yalnız kara kutu: parser %89", [bb],
          re.search(r"parser.py\s+118\s+10\s+44\s+8\s+89%", a2b),
          "asama2_coverage_yalniz_blackbox.txt")
    check("yalnız kara kutu: main %83", [bb],
          re.search(r"main.py\s+58\s+9\s+6\s+2\s+83%", a2b),
          "asama2_coverage_yalniz_blackbox.txt")


def section_4():
    a3 = raw("asama3_mccabe_radon.txt")
    rows = {
        "_classify": "| decision_engine | `_classify` | 10 | 5 |",
        "_segments": "| decision_engine | `_segments` | 7 | 7 |",
        "_clean_name_list": "| parser | `_clean_name_list` | 7 | 4 |",
        "parser3": ("| parser | `_parse_row`, `_find_duplicates`, `parse_csv` "
                    "| 5 / 5 / 4 | 5 / 5 / 5 |"),
        "analyze_csv": "| main | `analyze_csv` | 9 | 7 |",
    }
    pairs = [
        ("'_classify' 5", "_classify"), ("'_segments' 7", "_segments"),
        ("'_clean_name_list' 4", "_clean_name_list"), ("'_parse_row' 5", "parser3"),
        ("'_find_duplicates' 5", "parser3"), ("'parse_csv' 5", "parser3"),
        ("'analyze_csv' 7", "analyze_csv"), ("_classify - B (10)", "_classify"),
        ("_segments - B (7)", "_segments"), ("_clean_name_list - B (7)", "_clean_name_list"),
        ("_parse_row - A (5)", "parser3"), ("_find_duplicates - A (5)", "parser3"),
        ("parse_csv - A (4)", "parser3"), ("analyze_csv - B (9)", "analyze_csv"),
    ]
    for pattern, row in pairs:
        check(f"McCabe {pattern}", [rows[row]], pattern in a3, "asama3_mccabe_radon.txt")

    report_rows = {
        "Y1": "| Oluşabilir | {m} test | {b} test |", "Y3": "| Oluşabilir | {m} | {b} |",
        "Y5": "| Oluşabilir | {m} | {b} |", "Y8": "| Oluşabilir | {m} | {b} |",
        "Y10": "| Oluşabilir | {m} | {b} |",
    }
    traces = {name: json.loads(raw(f"asama3_yol_izleme_{name}.json"))
              for name in ("mevcut", "blackbox")}
    for name in ("mevcut", "blackbox"):
        counts = {k: len(v) for k, v in traces[name].items() if k.startswith("Y")}
        parts = [report_rows[y].format(m=len(traces["mevcut"].get(y, [])),
                                       b=len(traces["blackbox"].get(y, []))) for y in report_rows]
        parts.append("| **0** | **0** |")
        check(f"yol tablosu ({name}) {counts}, Y4 yok", parts,
              "Y4" not in traces[name] and set(counts) == set(report_rows),
              f"asama3_yol_izleme_{name}.json")


def mutation_stats(dirname):
    con = sqlite3.connect(D / dirname / "mutmut-cache.sqlite")
    query = """select s.filename, m.status, count(*) from Mutant m join Line l on m.line = l.id
               join SourceFile s on l.sourcefile = s.id group by 1, 2"""
    stats = {(f, s): n for f, s, n in con.execute(query)}
    survived = {row[0] for row in
                con.execute("select id from Mutant where status = 'bad_survived'")}
    con.close()
    return stats, survived


def section_5():
    accepted_text = ["94, 98, 101, 103, 105, 107, 110, 114", "| 11, 80, 82, 87 |", "| 84 |",
                     "| 176 |", "| 136 |", "- 42 (", "- 131 ("]
    for dirname in ("mutasyon_mevcut", "mutasyon_tumu", "mutasyon_tumu_v2"):
        stats, survived = mutation_stats(dirname)
        de = "src/decision_engine.py"
        pa = "src/parser.py"
        de_k, pa_k = stats.get((de, "ok_killed"), 0), stats.get((pa, "ok_killed"), 0)
        de_t = de_k + stats.get((de, "bad_survived"), 0)
        pa_t = pa_k + stats.get((pa, "bad_survived"), 0)
        killed, total = de_k + pa_k, sum(stats.values())
        parts = [
            f"{killed} / {total}", f"%{tr(100 * killed / total)}",
            f"%{tr(100 * killed / (total - 2))}",
            f"%{tr(100 * de_k / de_t)} / %{tr(100 * de_k / (de_t - 1))}",
            f"%{tr(100 * pa_k / pa_t)} / %{tr(100 * pa_k / (pa_t - 1))}",
            f"{total} mutant üretildi (decision_engine {de_t}, parser {pa_t})",
        ]
        check(f"{dirname}: skorlar ({killed}/{total})", parts, total == 181,
              f"{dirname}/mutmut-cache.sqlite")
        seconds = re.search(r"süre_sn: (\d+)", raw(f"{dirname}/results.txt")).group(1)
        check(f"{dirname}: süre {seconds} sn", [f"{seconds} sn"], True, f"{dirname}/results.txt")
        if dirname == "mutasyon_tumu_v2":
            listed = {42, 131, 94, 98, 101, 103, 105, 107, 110, 114, 11, 80, 82, 87, 84, 176, 136}
            check("hayatta kalan 17 mutant = eşdeğer + kabul edilenler", accepted_text,
                  survived == listed, f"{dirname}/mutmut-cache.sqlite -> {sorted(survived)}")


def section_4_and_6():
    check("Faz 4 sonrası 124 geçti + 1 xfail", ["124 geçti + 1 xfail"],
          "124 passed, 1 xfailed" in raw("asama4_pytest_tumu.txt"), "asama4_pytest_tumu.txt")
    fz = raw("asama4_fuzz_delim.txt")
    check("fuzz: tohum 1, 200.000 girdi, 770 / 1.541",
          ["200.000 rastgele girdinin 770'inde mutant 136, 1.541'inde mutant 138",
           "Tohum 1, 200.000 girdi"],
          all(s in fz for s in ("200000 rastgele girdi (tohum 1)", "mutant 136: 770",
                                "mutant 138: 1541")),
          "asama4_fuzz_delim.txt")
    pf = raw("perf_check_cikti.txt")
    perf = [
        ("1000", "| 1.000 | 11,11 ms | 0,41 | 10,55–11,57 | 0,77 MiB |",
         (11.11, 0.41, 10.55, 11.57, 0.77)),
        ("10000", "| 10.000 | 140,26 ms | 20,99 | 122,67–175,53 | 9,24 MiB |",
         (140.26, 20.99, 122.67, 175.53, 9.24)),
        ("50000", "| 50.000 | 1083,89 ms | 58,75 | 998,63–1150,46 | 46,53 MiB |",
         (1083.89, 58.75, 998.63, 1150.46, 46.53)),
    ]
    for size, row, values in perf:
        line = next((x for x in pf.splitlines() if x.strip().startswith(size + " |")), "")
        nums = tuple(float(x) for x in line.split("|")[1:6]) if line else ()
        check(f"performans {size} satır", [row], nums == values, "perf_check_cikti.txt")
    # Rapor gövdesinde (Ek A'dan önce) ölçüm olarak geçmemeli;
    # Ek A (DIR) yalnızca çıkarılma kararını anlatır.
    body = REPORT.split("## Ek A")[0]
    check("815,76 ms değeri rapor gövdesinden çıkarıldı", [], "815" not in body,
          "faz4_test_raporu.md (Ek A öncesi)")


def section_7_and_env():
    ci, dk = raw("asama6_ci_test_isi.txt"), raw("asama6_ci_docker_isi.txt")
    dep, env = raw("asama6_devreye_alma.txt"), raw("ortam_surumler.txt")
    check("CI Python 3.12.16", ["Python 3.12.16"], "Python 3.12.16" in ci,
          "asama6_ci_test_isi.txt")
    check("CI fastapi 0.166.0", ["fastapi 0.165.2 ve 0.166.0"],
          re.search(r"fastapi\s+0\.166\.0", ci), "asama6_ci_test_isi.txt")
    check("CI flake8 0, radon 3,33, 124 + 1 xfail, %100, 207 satır",
          ["124 geçti, 1 xfail; kapsam %100", "Ortalama 3,33", "Python 3.12'de 207"],
          "[Linter (flake8)] cikis kodu: 0" in ci and "3.3333" in ci
          and "124 passed, 1 xfailed" in ci
          and re.search(r"TOTAL\s+207\s+0\s+74\s+0\s+100%", ci), "asama6_ci_test_isi.txt")
    check("CI docker işi derlemesi başarılı",
          ["`docker build --no-cache -t telemetry-sentinel .` | Başarılı"],
          "naming to docker.io/library/telemetry-sentinel:latest done" in dk,
          "asama6_ci_docker_isi.txt")
    build = re.search(r"derleme_suresi_sn: ([\d.]+)", dep)
    size = re.search(r"imaj_boyutu: (\d+)MB", dep)
    check("derleme süresi, imaj boyutu, appuser",
          [f"{build.group(1).replace('.', ',')} sn, imaj {size.group(1)} MB", "(`appuser`)"],
          "cikis_kodu: 0" in dep and "calisan_kullanici: appuser" in dep, "asama6_devreye_alma.txt")
    health = re.search(r"saglikli_olma_suresi_sn: ([\d.]+)", dep)
    endpoints = ["GET / : 200", "GET /docs : 200", "GET /api/fleet : 200",
                 "GET /ornek.csv : 200 repodakiyle_ayni=evet",
                 "POST /api/analyze ornek.csv : 200", "record_count=13",
                 "POST /api/analyze x.exe : 415", "POST /api/analyze hatali satir : 422",
                 "saglik_durumu: healthy"]
    check("sağlık süresi ve uç noktalar",
          [f"{health.group(1).replace('.', ',')} saniyede", "415, hatalı satırda 422"],
          all(s in dep for s in endpoints), "asama6_devreye_alma.txt")
    check("filo.json canlı güncelleme", ["konteyner yeniden\n  başlatılmadan güncellendi"],
          'once : {"otobusler":["B1","B2"]' in dep
          and 'sonra: {"otobusler":["B1","B2","B3","B4"]' in dep,
          "asama6_devreye_alma.txt")
    check("Docker 29.6.1, Compose v5.2.0", ["Docker 29.6.1", "Docker Compose v5.2.0"],
          "server=29.6.1" in env and "v5.2.0" in env, "ortam_surumler.txt")
    tools = {"pytest": "9.2.0", "pytest-cov": "7.1.0", "coverage": "7.18.0", "flake8": "7.5.0",
             "mccabe": "0.7.0", "radon": "6.0.1", "fastapi": "0.165.2", "httpx": "0.29.0"}
    check("yerel araç sürümleri", [f"{name} {ver}" for name, ver in tools.items()],
          all(re.search(rf"^{re.escape(n)}\s+{re.escape(v)}$", env, re.M)
              for n, v in tools.items()),
          "ortam_surumler.txt")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    section_1_2()
    section_4()
    section_5()
    section_4_and_6()
    section_7_and_env()
    for ok, label, note in RESULTS:
        print(f"{'UYUŞUYOR  ' if ok else 'UYUŞMUYOR '} {label}  <- {note}")
    passed = sum(ok for ok, _, _ in RESULTS)
    print(f"\n{passed}/{len(RESULTS)} kontrol rapor ve ham çıktılarla uyuşuyor")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
