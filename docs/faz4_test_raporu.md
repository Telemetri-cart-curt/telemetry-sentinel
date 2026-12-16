# Faz 4 Test ve Kalite Güvence Raporu — Telemetry Sentinel

Hazırlayan: Kalite Güvence ve Test Uzmanı · Tarih: 09.12.2026
Ham ölçüm çıktıları: `docs/olcumler/`

## 1. Ortam ve araçlar

| Kullanım | Ortam |
|---|---|
| Yerel testler, kapsam, flake8, radon, performans | Windows 11, Python 3.14.4 (`.venv`), pytest 9.2.0, pytest-cov 7.1.0, coverage 7.18.0, flake8 7.5.0 (mccabe 0.7.0), radon 6.0.1, fastapi 0.165.2, httpx 0.29.0 |
| Mutasyon testi | Docker 29.6.1, `python:3.12-slim`, mutmut 2.5.1 (`mutation/Dockerfile`) |
| Devreye alma ve CI taklidi | Docker Compose v5.2.0; CI adımları `python:3.12-slim` (Python 3.12.16) içinde çalıştırıldı |

mutmut 3.10 bu projede kullanılamadı. Bu sürüm modül adlarından `src.` önekini siliyor
(`stats.py:165`), projenin testleri ise kodu `src.decision_engine` adıyla içe aktarıyor.
Bu nedenle kodu yerinde değiştiren mutmut 2.5.1 seçildi; `src/` klasöründe hiçbir değişiklik yapılmadı.

## 2. Doğrulama ve kapsam

| Ölçüm | Faz 4 öncesi | Faz 4 sonrası |
|---|---|---|
| Test sayısı (`pytest`) | 83 geçti | 124 geçti + 1 xfail (BULGU-1) |
| src satır / dal kapsamı | %100 / %100 (196 satır, 74 dal) | %100 / %100 |
| main.py kapsamı (`--cov=main`, ek ölçüm) | %94 (48–50 ve 68–69. satırlar kapsanmıyor) | %97 (68–69. satırlar kapsanmıyor) |
| Yalnızca kara kutu testleriyle kapsam | — | decision_engine %100, parser %89, main %83 |
| flake8 (`src tests main.py`) | 0 bulgu | 0 bulgu |

Eklenen testler: `tests/test_blackbox.py` (34 test) ve `tests/test_mutation_killers.py` (7 test + 1 xfail).
`src/` klasörü değiştirilmedi. Projenin "%100 kapsam" değeri yalnızca `src` klasörü için geçerli;
main.py bu ölçüme dahil değil (Q3).

## 3. Kara kutu testleri

Beklenen sonuçlar koddan değil, README'deki gereksinimlerden türetildi.
Testler `POST /api/analyze` uç noktası üzerinden çalışıyor.

| Teknik | Yeni eklenen senaryolar | Sonuç |
|---|---|---|
| Eşdeğer sınıf (EP) | EP-01 örnek dosyanın tam sonucu, 03 fazla sütun, 04 eksik başlık, 07 hatalı zaman biçimi (7 alt durum), 09 tanımsız otobüs ve sensör, 10 büyük/küçük harf, 11 tekrarlanan satır, 14 Türkçe karakterli cp1254 dosya, 15 `.CSV` uzantısı | Hepsi geçti |
| Sınır değer (SD) | SD-01 1 saniyelik kesinti, 03 aynı anda başlayıp biten kesintiler, 04 bitiş anının aralığa dahil olmaması, 06 iç içe kesintiler, 07 bir otobüs hariç tüm filo, 08 istasyon arızasının bitiş sınırı, 09 00:00:00–23:59:59, 10/11 tam 5 MB ve 5 MB + 1 bayt, 12a/12b 20 ve 21 hata | Hepsi geçti |
| Karar tablosu (KR) | KR-01, 02, 05 ve SD-05 mesaj cümleleri; KR-03 iki otobüs farklı aralıkta; 04 otobüs ve sensör arızası aynı anda; 07 tek otobüslü filo; 08 filoya 4. otobüs eklenmesi | Hepsi geçti |

Zaten var olan senaryolar (EP-02, 05, 06, 08, 12, 13, 16; SD-02) tekrar yazılmadı.
Gereksinimde tanımlanmamış üç durum ekip kararıyla belirlendi (Q5):

- EP-10: Adlar filo.json ile büyük/küçük harf dahil birebir aynı olmalı; değilse 422.
- EP-11: Birebir tekrarlanan satır 422 döner ve satır numarası mesajda verilir.
- SD-12b: 21 hata olduğunda `total_errors = 21` dönmeli (Q4).

Eksik kalan nokta: 100.000 kayıt sınırı README'de geçmediği için bu tabloya alınmadı.
Bu eksikliği mutasyon testi ortaya çıkardı (Q7).

## 4. McCabe incelemesi

| Modül | Fonksiyon | radon cc | mccabe (flake8) |
|---|---|---|---|
| decision_engine | `_classify` | 10 | 5 |
| decision_engine | `_segments` | 7 | 7 |
| parser | `_clean_name_list` | 7 | 4 |
| parser | `_parse_row`, `_find_duplicates`, `parse_csv` | 5 / 5 / 4 | 5 / 5 / 5 |
| main | `analyze_csv` | 9 | 7 |

Modül ortalamaları (radon): decision_engine 3,89; parser 3,06; src geneli 3,33; main.py 2,71.
Bakım kolaylığı indeksi (radon mi): decision_engine 57,29 (A); parser 51,58 (A).

**İki aracın neden farklı sonuç verdiği:** radon, `and`/`or` operatörlerini ve kavrayıcıların
içindeki `for`/`if` yapılarını da karar noktası sayıyor; mccabe saymıyor. Bu yüzden bir karmaşıklık
değeri raporlanırken hangi araçla ölçüldüğü de yazılmalıdır.

**Aşama 1'deki yanlış yorum (Q1):** Aşama 1'de "`_classify` V(G)=10 ile flake8 sınırında" diye
yazılmıştı. Bu yanlıştı: flake8 karmaşıklığı mccabe ile ölçüyor ve bu fonksiyon için değer 5.
En yüksek mccabe değeri 7 (`_segments`, `analyze_csv`); sınır olan 10'un altında.

**`_classify` için elle V(G) hesabı** (kontrol akış grafikleri Ek B'de):

- Koşul düzeyinde (radon'un yaklaşımı): 9 karar düğümü + 1 = **10**; E − N + 2 = 26 − 18 + 2 = **10**. radon ile aynı.
- Deyim düzeyinde (mccabe'nin yaklaşımı): 4 karar düğümü + 1 = **5**; E − N + 2 = 14 − 11 + 2 = **5**. mccabe ile aynı.

**Bağımsız yollar:** Bir temel yol seçilip her karar düğümü tek tek ters çevrildi.
Hangi testin hangi yolu çalıştırdığı `scripts/path_trace_plugin.py` ile ölçüldü.

| Yol | Durum | Faz 4 öncesi 83 test | Kara kutu testleri |
|---|---|---|---|
| Y1 temel yol (çok otobüslü filo, ilk otobüste ilk sensör kesik) | Oluşabilir | 15 test | 8 test |
| Y3 ilk otobüs tamamen kesik | Oluşabilir | 8 | 8 |
| **Y4 tek otobüslü filo, sensörlerin bir kısmı kesik** | Oluşabilir | **0** | **0** |
| Y5 istasyon | Oluşabilir | 10 | 3 |
| Y8 ilk otobüs sağlam, başka bir otobüs kesik | Oluşabilir | 11 | 4 |
| Y10 ilk sensör sağlam, diğer sensör kesik | Oluşabilir | 5 | 2 |
| Y2, Y6, Y9 | Oluşamaz: filo.json boş liste kabul etmiyor | — | — |
| Y7 | Tek başına oluşamaz: P6 her zaman P2 ile aynı değeri alıyor | Y3 ile birlikte | Y3 ile birlikte |

Dal kapsamı %100 olmasına rağmen Y4 yolu hiçbir testte çalışmıyor (Q6).

## 5. Mutasyon testi

181 mutant üretildi (decision_engine 68, parser 113).

| | Faz 4 öncesi 83 test | 117 test (+ kara kutu) | 125 test (+ mutasyon testleri) |
|---|---|---|---|
| Öldürülen / toplam | 152 / 181 | 152 / 181 | **164 / 181** |
| Ham skor | %83,98 | %83,98 | **%90,61** |
| Düzeltilmiş skor (eşdeğer 2 mutant hariç) | %84,92 | %84,92 | **%91,62** |
| decision_engine (ham / düzeltilmiş) | %94,12 / %95,52 | aynı | %97,06 / %98,51 |
| parser (ham / düzeltilmiş) | %77,88 / %78,57 | aynı | %86,73 / %87,50 |
| Süre | 224 sn | 300 sn | 335 sn |

- Kapsam %100 olduğu halde başlangıçta 27 gerçek mutant hayatta kaldı. Kapsam yalnızca kodun
  çalıştığını gösterir; testlerin hataları yakalayıp yakalamadığını göstermez.
- Kara kutu testleri yeni mutant öldürmedi. Hayatta kalanların hiçbiri karar mantığıyla ilgili değildi.
- Mutasyon testleri 12 mutantı öldürdü: 7, 8, 76, 117, 130, 138, 149, 150, 152, 154, 155, 156
  (Q7: 76, 152, 154, 155, 156; Q8: 117, 149, 150).

**Sınıflandırmada yapılan düzeltme (136/138):** Mutant 136 ve 138 önce test zayıflığı sayılmıştı.
Ardından ikisinin de aslında eşdeğer olduğu düşünüldü. Bu yorum `scripts/fuzz_delim.py` ile sınandı:
200.000 rastgele girdinin 770'inde mutant 136, 1.541'inde mutant 138 orijinalden farklı sonuç verdi.
Yani ikisi de eşdeğer değil. Mutant 138'i öldürecek testi yazarken BULGU-1 bulundu.

**Eşdeğer mutantlar (skordan çıkarıldı):**

- 42 (`+=` yerine `-=`): Sayaçtaki değerlerin işareti tersine dönüyor, ama kod yalnızca "sıfır mı" ve "anahtar var mı" diye bakıyor.
- 131 (`split(..., 1)` yerine `split(..., 2)`): Bölme sayısı ne olursa olsun `[0]` elemanı değişmiyor.

**Kabul edilen hayatta kalanlar (bilinçli olarak test yazılmadı):**

| Mutantlar | Gerekçe |
|---|---|
| 94, 98, 101, 103, 105, 107, 110, 114 | Hata mesajı metinleri (filo.json hataları ve `CsvFormatError` metni). Sınıflandırılan davranış etkilenmiyor; öncelik düşük. |
| 11, 80, 82, 87 | `frozen=True` değeri `False` oluyor. Uygulamanın davranışı değişmiyor; yalnızca değiştirilemezlik sözleşmesi bozuluyor. |
| 84 | `Outage.line` varsayılan değeri. Uygulama kodu bu değeri her zaman açıkça veriyor. |
| 176 | `lstrip` mutasyonu yalnızca "X" harfiyle başlayan yapay bir dosyada fark yaratıyor. |
| 136 | Yalnızca ilk satırda `;`, `,` ve bozuk bir tırnak işareti aynı anda bulunursa fark yaratıyor. |

## 6. Performans

`scripts/perf_check.py` ile ölçüldü: 3×3 filo, tohum 42, her boyut 5 kez çalıştırıldı, ısınma turu ölçüme dahil edilmedi.
Ölçülen süre `parse_csv` + `analyze` toplamıdır. Bellek, tracemalloc ile ayrı turlarda ölçüldü.

| Satır | Ortalama süre | Standart sapma | Min–Maks | Ortalama tepe bellek |
|---|---|---|---|---|
| 1.000 | 11,11 ms | 0,41 | 10,55–11,57 | 0,77 MiB |
| 10.000 | 140,26 ms | 20,99 | 122,67–175,53 | 9,24 MiB |
| 50.000 | 1083,89 ms | 58,75 | 998,63–1150,46 | 46,53 MiB |

Süre ve bellek, satır sayısıyla yaklaşık doğrusal artıyor. Standart sapma ve min–maks değerleri,
sürenin makinenin anlık yüküne göre değiştiğini gösteriyor.

## 7. Docker ve CI

**Devreye alma (`docker-compose up --build -d`, `scripts/deploy_check.sh` ile ölçüldü):**

- Konteyner, `up` komutunun başından itibaren 32,2 saniyede sağlık kontrolünden geçti (healthy).
  Dockerfile'daki `HEALTHCHECK --interval=30s` ayarı nedeniyle ilk kontrol yaklaşık 30. saniyede çalışıyor.
- `/`, `/docs`, `/api/fleet` ve `/ornek.csv` 200 döndü.
- Örnek CSV analizinin sonucu EP-01 testindeki beklenen sonuçla birebir aynı çıktı.
- Hatalı uzantıda 415, hatalı satırda 422 döndü.
- Ayrı bir konteynerde, filo dosyası değiştirildiğinde `/api/fleet` cevabı konteyner yeniden
  başlatılmadan güncellendi. Bu deneme bir klasör bağlanarak yapıldı; compose ise tek bir dosya bağlıyor.

**CI (`.github/workflows/ci.yml`):** Repo GitHub'a bağlı değil. Adımlar yerelde, aynı Python
sürümüyle (3.12.16) taklit edildi.

| Adım | Sonuç |
|---|---|
| `pip install -r requirements-dev.txt` | Başarılı |
| `flake8 src tests main.py` | 0 bulgu |
| `radon cc src -a` | Ortalama 3,33. Bu adımın bir eşiği yok, yalnızca rapor veriyor. |
| `pytest --cov=src --cov-fail-under=85` | 124 geçti, 1 xfail; kapsam %100 |
| `docker build --no-cache -t telemetry-sentinel .` | Başarılı, 9,3 sn, imaj 236 MB, uygulama root olmayan kullanıcıyla (`appuser`) çalışıyor |

Sonuç: CI yeşil çıkıyor ve yeni test dosyaları ek bir ayar gerekmeden otomatik olarak çalışıyor.

Not: coverage aracı satırları Python sürümüne göre farklı sayıyor. Python 3.12'de 207,
Python 3.14'te 196 satır görünüyor; kapsam ikisinde de %100.

## 8. Bulgular

| No | Tür | Bulgu | Kim ele alacak | Durum |
|---|---|---|---|---|
| **BULGU-1** | Kod hatası | `;` ile ayrılmış bir dosya boş satırla başlarsa reddediliyor (422). Virgülle ayrılmış dosya aynı durumda kabul ediliyor. README ile çelişiyor. Kök neden: `src/parser.py:131` ayracı yalnızca fiziksel ilk satıra bakarak seçiyor. Testi `xfail(strict=True)` ile işaretli. | Veri İşleme ve Algoritma Geliştiricisi | Açık |
| Q1 | Raporlama hatası | Aşama 1'deki "`_classify` flake8 sınırında" yorumu yanlıştı; mccabe değeri 5. | Kalite Güvence ve Test Uzmanı | Kapalı (düzeltildi) |
| Q2 | Test kalitesi | `test_turkce_excel_kodlamasi` testi yalnızca ASCII metin kullanıyor; cp1254 kod yolunu çalıştırmıyor. Bu yol EP-14 ile kapsandı, ama testin adı yanıltıcı kalıyor. | Veri İşleme ve Algoritma Geliştiricisi | Kısmen kapalı |
| Q3 | Rapor düzeltmesi | "%100 kapsam" yalnızca `src` için geçerli; main.py dahil değil (main.py %97). | Proje Lideri | Açık |
| Q4 | Belge tutarsızlığı | README "tüm hatalar gösterilir" diyor, oysa ilk 20 hata gösteriliyor. Öneri: README'ye "ilk 20 hata gösterilir, kalanların sayısı belirtilir" yazılması. | Proje Lideri | Açık |
| Q5 | Gereksinim boşluğu | Adlarda büyük/küçük harf duyarlılığı (EP-10) ve tekrarlanan satırın hata olması (EP-11) README'de yazmıyor. Davranış ekip kararına uygun. | Proje Lideri | Açık |
| Q6 | Yol kapsamı | Y4 bağımsız yolu (tek otobüslü filo, sensörlerin bir kısmı kesik) hiçbir testte çalışmıyor. | Veri İşleme ve Algoritma Geliştiricisi | Açık |
| Q7 | Test zayıflığı | 100.000 kayıt sınırı (`MAX_ROWS`) tam sınır değeriyle test edilmemişti (mutant 76, 152, 154, 155, 156). | Kalite Güvence ve Test Uzmanı | Kapalı (mutasyon testleriyle) |
| Q8 | Test zayıflığı | Hata mesajları yalnızca parça olarak (`in`, `startswith`) kontrol ediliyordu (mutant 117, 149, 150). Kalan mesaj mutantları Bölüm 5'te kabul edildi. | Kalite Güvence ve Test Uzmanı | Kapalı (mutasyon testleriyle) |
| Q9 | Doğrulanamayan iddialar | Eski rapordaki şu iddialar kodla uyuşmuyor: "20 MB dosya sınırı" yanlış, kodda 5 MB; "Pandas kullanımı" yanlış, standart `csv` modülü kullanılıyor; "Chain of Responsibility deseni" kodda yok, kurallar tek fonksiyonda sıralı `if` yapısıyla uygulanıyor; "CSV injection temizleme" kodda yok. Doğrulanan iddialar: 83 test, uzantı kontrolü, `src` için ortalama McCabe 3,3. | Proje Lideri | Açık |
| Q10 | CI ve devreye alma | Docker işi konteyneri çalıştırıp denemiyor; radon adımının eşiği yok; bağımlılık sürümleri sabitlenmemiş (aynı gün fastapi 0.165.2 ve 0.166.0 kuruldu); `scripts/` flake8 dışında; main.py kapsam eşiğine dahil değil. | Proje Lideri | Açık (öneri) |

## 9. Tekrarlanabilirlik

| Ne | Komut | Tohum / not |
|---|---|---|
| Testler ve kapsam | `pytest --cov=src --cov=main --cov-branch --cov-report=term-missing` | — |
| Statik analiz | `flake8 src tests main.py scripts` · `radon cc src main.py -s -a` · `radon mi src -s` · `python -m mccabe --min 1 <dosya>` | — |
| Performans | `python scripts/perf_check.py` | Tohum 42, 5 tekrar |
| Yol izleme | `PYTHONPATH=scripts pytest <test dosyaları> -p path_trace_plugin` | Çıktı: `PATH_TRACE_OUT` |
| Ayraç rastgele testi | `python scripts/fuzz_delim.py` | Tohum 1, 200.000 girdi |
| Mutasyon testi | `docker build -f mutation/Dockerfile -t telemetry-sentinel-mutmut .` sonra `docker run --rm -v "<proje>:/proje:ro" -v "<çıktı>:/cikti" telemetry-sentinel-mutmut {say\|mevcut\|tumu}` | mutmut 2.5.1, Python 3.12 |
| Devreye alma | `bash scripts/deploy_check.sh` (derleme, `docker-compose up --build -d`, uç noktalar, filo güncelleme, durdurma) | — |
| Rapor doğrulama | `python scripts/verify_report.py` (rapordaki sayıları ham çıktılarla karşılaştırır) | — |

Ham çıktılar: `docs/olcumler/` (ortam_surumler.txt, asama1_\*, asama2_\*, asama3_\*, asama4_\*, asama6_\*, mutasyon_mevcut/, mutasyon_tumu/, mutasyon_tumu_v2/, perf_check_cikti.txt).

## Ek A: Yapay zekâ kullanımı (DIR beyanı)

| Aşama | YZ'den istenen | Benim kararım veya düzeltmem | Nasıl doğrulandı |
|---|---|---|---|
| 0–1 | Repoyu tanıma, ölçümler, performans scripti | `.venv` kurulumuna onay verdim; 5 MB/20 MB farkının raporlanmasını istedim | Komut çıktıları dosyaya kaydedildi |
| Kapsam | — | Beyaz kutu testlerini kapsam dışı bıraktım (ekip görev dağılımı); SUS aşamasını şimdilik erteledim | — |
| 2 | Kara kutu test tablosu ve testler | Tabloyu onayladım; EP-10, EP-11 ve SD-12b'nin beklenen sonuçlarını ben belirledim | 34 test çalıştırıldı |
| 3 | McCabe ve yol tablosu | Yol izleme aracının repoya taşınmasını istedim | Eklentinin çıktısı, repodaki kopyasıyla birebir aynı çıktı |
| 4 | Mutasyon testi | Yalnızca A ve B grupları için test yazılmasını istedim; C grubu ve 136 kabul edildi; xfail yaklaşımını onayladım | Mutasyon testi yeniden çalıştırıldı (164/181) |
| — | YZ'nin hataları | Q1 yorumu ile 136/138 sınıflandırması yanlıştı; Aşama 6'daki "~16 sn" sağlık süresi, geçen saniye yerine döngü sayısı sayılarak ölçülmüştü. Üçü de ölçümle düzeltildi | mccabe çıktısı, fuzz_delim, deploy_check |
| 6 | Docker ve CI | GitHub'a gönderilmemesini ve her şeyin yerelde yapılmasını istedim | Komut çıktıları dosyaya kaydedildi |
| 7 | Rapor taslağı | Kişi adları yerine rollerin yazılmasını, bulgu numaralarının yeniden düzenlenmesini istedim; kaydı olmayan ölçümlerin yeniden ölçülmesini, tekrarlanamayan 815,76 ms değerinin çıkarılmasını istedim | `scripts/verify_report.py`: rapordaki sayılar ham çıktılarla karşılaştırıldı |

## Ek B: `_classify` kontrol akış grafikleri

Kaynak: `src/decision_engine.py`, 90–105. satırlar. ◇ karar düğümünü, D/Y doğru/yanlış kolunu gösterir.

### B.1 Koşul düzeyi (radon'un yaklaşımı)

Her atomik koşul ve her kavrayıcı döngüsü ayrı bir düğümdür.

```
N1  all_sensors = set(fleet.sensors)
N2  ◇P1 küme kavrayıcı: sıradaki bus var mı?        (satır 93)
N3  ◇P2 down.get(bus) >= all_sensors ?              (satır 93, filtre)
N4  fully_down'a ekle
N5  ◇P3 len(fleet.buses) > 1 ?                      (satır 95)
N6  ◇P4 len(fully_down) == len(fleet.buses) ?       (satır 95, and'in sağ tarafı)
N7  return [Finding(STATION)]
N8  findings = []
N9  ◇P5 for bus in fleet.buses: sıradaki var mı?    (satır 99)
N10 ◇P6 bus in fully_down ?                         (satır 100)
N11 append(BUS)
N12 ◇P7 down.get(bus) ?                             (satır 102, elif)
N13 ◇P8 üreteç: sıradaki s var mı?                  (satır 103)
N14 ◇P9 s in down[bus] ?                            (satır 103, filtre)
N15 s'yi tuple'a ekle
N16 append(SENSOR)
N17 return findings
N18 ÇIKIŞ

N1→N2   N2→N3 (var)   N2→N5 (bitti)   N3→N4 (D)   N3→N2 (Y)   N4→N2
N5→N6 (D)   N5→N8 (Y)   N6→N7 (D)   N6→N8 (Y)   N7→N18
N8→N9   N9→N10 (var)   N9→N17 (bitti)   N10→N11 (D)   N10→N12 (Y)   N11→N9
N12→N13 (D)   N12→N9 (Y)   N13→N14 (var)   N13→N16 (bitti)
N14→N15 (D)   N14→N13 (Y)   N15→N13   N16→N9   N17→N18
```

N = 18, E = 26, karar düğümleri P1–P9 → V(G) = 9 + 1 = 26 − 18 + 2 = **10** (radon: 10).

### B.2 Deyim düzeyi (mccabe/flake8'in yaklaşımı)

Bileşik koşul tek düğümdür; kavrayıcılar tek deyim sayılır.

```
A  all_sensors, fully_down (kavrayıcı tek deyim)
B  ◇ if len>1 and hepsi kesik      C  return STATION
D  findings = []                    E  ◇ for bus
F  ◇ if bus in fully_down           G  append BUS
H  ◇ elif down.get(bus)             I  sensors=...; append SENSOR
J  return findings                  X  ÇIKIŞ

A→B  B→C  B→D  C→X  D→E  E→F  E→J  F→G  F→H  G→E  H→I  H→E  I→E  J→X
```

N = 11, E = 14, karar düğümleri B, E, F, H → V(G) = 4 + 1 = 14 − 11 + 2 = **5** (mccabe: 5).
