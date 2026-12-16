#!/usr/bin/env bash
# Mutasyon testi çalıştırıcısı (konteyner içinde çalışır).
#
# Proje /proje altına SALT OKUNUR bağlanır; kod /work içindeki kopyada
# mutasyona uğratılır. Sonuçlar yalnızca /cikti klasörüne yazılır.
#
# Kullanım (proje kökünden, Git Bash; PowerShell'de ${PWD} kullanın):
#   docker run --rm -v "$(pwd -W):/proje:ro" telemetry-sentinel-mutmut say
#   docker run --rm -v "$(pwd -W):/proje:ro" \
#       -v "$(pwd -W)/docs/olcumler/mutasyon_mevcut:/cikti" telemetry-sentinel-mutmut mevcut
#   docker run --rm -v "$(pwd -W):/proje:ro" \
#       -v "$(pwd -W)/docs/olcumler/mutasyon_tumu:/cikti" telemetry-sentinel-mutmut tumu
#
# Modlar:
#   say     yalnızca mutant sayısını yazar, test çalıştırmaz
#   mevcut  yalnızca Faz 4 öncesi 83 test (test_engine, test_parser, test_api)
#   tumu    tüm testler (yukarıdakiler + test_blackbox)
set -euo pipefail

MODE="${1:-say}"
TARGETS="src/decision_engine.py,src/parser.py"
EXISTING_TESTS="tests/test_engine.py tests/test_parser.py tests/test_api.py"

rm -rf /work/* /work/.mutmut-cache
cd /proje
cp -r main.py index.html filo.json ornek.csv setup.cfg src tests /work/
cd /work

case "$MODE" in
  say)
    python - "$TARGETS" <<'EOF'
import sys
from mutmut import ALL, Context, mutate
total = 0
for path in sys.argv[1].split(","):
    with open(path, encoding="utf-8") as fh:
        _, count = mutate(Context(source=fh.read(), filename=path, mutation_id=ALL))
    print(f"{path}: {count} mutant")
    total += count
print(f"toplam: {total} mutant")
EOF
    exit 0
    ;;
  mevcut) TESTS="$EXISTING_TESTS" ;;
  tumu)   TESTS="tests" ;;
  *) echo "Bilinmeyen mod: $MODE (say | mevcut | tumu)"; exit 1 ;;
esac

RUNNER="python -m pytest -x -q -p no:cacheprovider $TESTS"
echo "mutmut $(pip show mutmut | sed -n 's/^Version: //p') | runner: $RUNNER"
date -u +"başlangıç (UTC): %F %T"
started=$(date +%s)

set +e
mutmut run --paths-to-mutate "$TARGETS" --tests-dir tests/ --runner "$RUNNER" --no-progress
run_rc=$?
set -e

finished=$(date +%s)
date -u +"bitiş (UTC): %F %T"
echo "toplam süre: $((finished - started)) sn | mutmut çıkış kodu: $run_rc"

mkdir -p /cikti
{
  echo "mod: $MODE"
  echo "runner: $RUNNER"
  echo "süre_sn: $((finished - started))"
  echo "mutmut_cikis_kodu: $run_rc"
  echo
  mutmut results
} | tee /cikti/results.txt

mutmut junitxml > /cikti/junit.xml || true
# Hayatta kalan her mutantın farkı (diff)
for id in $(mutmut result-ids survived 2>/dev/null); do
  echo "===== mutant $id"
  mutmut show "$id"
done > /cikti/survived_diffs.txt || true
cp .mutmut-cache /cikti/mutmut-cache.sqlite
echo "Sonuçlar /cikti klasörüne yazıldı."
