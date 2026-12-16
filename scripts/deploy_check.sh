#!/usr/bin/env bash
# Devreye alma kontrolü (Faz 4, Aşama 6). Proje kökünden çalıştırın (Git Bash veya Linux):
#   bash scripts/deploy_check.sh | tee docs/olcumler/asama6_devreye_alma.txt
#
# Adımlar:
#   1. CI'daki docker işiyle aynı: docker build --no-cache (süre ve imaj boyutu)
#   2. README'deki tek komut: docker-compose up --build -d, sağlık kontrolüne geçiş süresi
#   3. Uç noktalar: /, /docs, /api/fleet, /ornek.csv, /api/analyze (geçerli, .exe, hatalı satır)
#   4. filo.json'un konteyner çalışırken değiştirilmesi (ayrı konteyner, geçici filo dosyası;
#      projedeki filo.json'a dokunulmaz)
#   5. Konteynerlerin durdurulması (docker-compose down)
set -uo pipefail
export MSYS_NO_PATHCONV=1

BASE=http://localhost:8000
TRIAL_PORT=8001
TRIAL_NAME=ts-filo-deneme
# Windows programları (curl.exe, python.exe) Git Bash'in /tmp yolunu görmez: yolları çevir.
host_path() { if command -v cygpath >/dev/null; then cygpath -w "$1"; else echo "$1"; fi; }
now() { date +%s.%N; }
elapsed() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.1f", b - a }'; }
code_of() { curl -s -o /dev/null -w "%{http_code}" "$@"; }

cleanup() {
  docker stop "$TRIAL_NAME" >/dev/null 2>&1
  docker-compose down >/dev/null 2>&1
  [ -n "${TMP_DIR:-}" ] && rm -rf "$TMP_DIR"
}
trap cleanup EXIT

TMP_DIR=$(mktemp -d)
TMP_HOST=$(host_path "$TMP_DIR")
echo "tarih (UTC): $(date -u +'%F %T')"
echo "docker: $(docker version --format '{{.Server.Version}}') | $(docker-compose version)"

echo
echo "== 1. docker build --no-cache -t telemetry-sentinel ."
# Windows'ta Docker bağlam dosyası geçici olarak kilitlenebiliyor: en fazla 3 deneme.
# Süre yalnızca başarılı denemeden ölçülür.
rc=1
for attempt in 1 2 3; do
  t0=$(now)
  docker build --no-cache -q -t telemetry-sentinel . >/dev/null
  rc=$?
  t1=$(now)
  [ $rc -eq 0 ] && break
  echo "deneme $attempt basarisiz (cikis kodu $rc), tekrar deneniyor"
  sleep 2
done
echo "cikis_kodu: $rc (deneme sayisi: $attempt)"
if [ $rc -eq 0 ]; then
  echo "derleme_suresi_sn: $(elapsed "$t0" "$t1")"
else
  echo "derleme_suresi_sn: OLCULEMEDI"
fi
echo "imaj_boyutu: $(docker image ls telemetry-sentinel:latest --format '{{.Size}}')"
echo "calisan_kullanici: $(docker run --rm --entrypoint whoami telemetry-sentinel)"

echo
echo "== 2. docker-compose up --build -d"
t0=$(now)
docker-compose up --build -d >/dev/null 2>&1
echo "cikis_kodu: $?"
status=starting
for _ in $(seq 1 120); do
  status=$(docker inspect -f '{{.State.Health.Status}}' telemetry-sentinel 2>/dev/null)
  [ "$status" != "starting" ] && break
  sleep 0.5
done
t1=$(now)
echo "saglik_durumu: $status"
echo "saglikli_olma_suresi_sn: $(elapsed "$t0" "$t1")   (up komutunun başından itibaren)"

echo
echo "== 3. Uç noktalar"
echo "GET / : $(code_of "$BASE/")"
echo "GET /docs : $(code_of "$BASE/docs")"
echo "GET /api/fleet : $(code_of "$BASE/api/fleet") $(curl -s "$BASE/api/fleet")"
curl -s -o "$TMP_HOST/ornek_indirilen.csv" "$BASE/ornek.csv"
if cmp -s "$TMP_DIR/ornek_indirilen.csv" ornek.csv; then same=evet; else same=hayir; fi
echo "GET /ornek.csv : $(code_of "$BASE/ornek.csv") repodakiyle_ayni=$same"
echo "POST /api/analyze ornek.csv : $(code_of -F "file=@ornek.csv;type=text/csv" "$BASE/api/analyze")"
curl -s -F "file=@ornek.csv;type=text/csv" "$BASE/api/analyze" > "$TMP_DIR/analiz.json"
python - "$TMP_HOST/analiz.json" <<'EOF'
import json, sys
sys.stdout.reconfigure(encoding="utf-8")
with open(sys.argv[1], encoding="utf-8") as fh:
    body = json.load(fh)
print(f"  record_count={body['record_count']} summary={body['summary']}")
for f in body["findings"]:
    print(f"  kural {f['rule']} | {f['message']}")
EOF
echo "POST /api/analyze x.exe : $(code_of -F "file=@ornek.csv;filename=x.exe" "$BASE/api/analyze")"
printf 'otobus,sensor,baslangic,bitis\nB9,S1,00:00:02,00:00:09\n' > "$TMP_DIR/hatali.csv"
echo "POST /api/analyze hatali satir : $(code_of -F "file=@$TMP_HOST/hatali.csv" "$BASE/api/analyze")"

echo
echo "== 4. filo.json canlı güncelleme (ayrı konteyner, port $TRIAL_PORT)"
mkdir -p "$TMP_DIR/filo"
printf '{"otobusler": ["B1", "B2"], "sensorler": ["S1"]}' > "$TMP_DIR/filo/filo.json"
docker run -d --rm --name "$TRIAL_NAME" -p "$TRIAL_PORT:8000" \
  -v "$(host_path "$TMP_DIR/filo"):/app/filo_dir:ro" \
  -e FILO_DOSYASI=/app/filo_dir/filo.json telemetry-sentinel >/dev/null
for _ in $(seq 1 40); do curl -s "localhost:$TRIAL_PORT/api/fleet" >/dev/null && break; sleep 0.5; done
echo "once : $(curl -s "localhost:$TRIAL_PORT/api/fleet")"
printf '{"otobusler": ["B1", "B2", "B3", "B4"], "sensorler": ["S1", "S2"]}' > "$TMP_DIR/filo/filo.json"
echo "sonra: $(curl -s "localhost:$TRIAL_PORT/api/fleet")   (konteyner yeniden başlatılmadı)"

echo
echo "== 5. Durdurma"
docker stop "$TRIAL_NAME" >/dev/null 2>&1 && echo "deneme konteyneri durduruldu"
docker-compose down >/dev/null 2>&1 && echo "docker-compose down tamam"
left=$(docker ps --filter name=telemetry-sentinel --filter name="$TRIAL_NAME" -q | wc -l)
echo "calisan_proje_konteyneri: $left"
