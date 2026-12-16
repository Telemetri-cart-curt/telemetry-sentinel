"""Mutasyon testinde hayatta kalan mutantları öldürmek için eklenen testler (Faz 4, Aşama 4).

Her test, hangi mutmut mutantını hedeflediğini belirtir. Numaralar
docs/olcumler/mutasyon_tumu/survived_diffs.txt ile aynıdır.

A grubu: 100.000 kayıt sınırının tam kendisi (mutant 76, 152, 154, 155, 156)
B grubu: hata mesajlarının tam metni (117, 149, 150), ayraç seçimi (130, 138),
         API'deki kural numarası (7, 8)
"""

import pytest
from conftest import make_csv, t

from src.parser import MAX_ROWS, CsvFormatError, parse_csv, parse_time

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

HEADER = "otobus,sensor,baslangic,bitis"
ALL = ("S1", "S2", "S3")


def csv_errors(text, fleet):
    with pytest.raises(CsvFormatError) as info:
        parse_csv(text, fleet)
    return [str(e) for e in info.value.errors], info.value.total


def rows_with_one_cell(count):
    """count adet tek sütunlu (hatalı) veri satırı. Hızlıdır: satırlar sütun
    sayısı kontrolünde hemen reddedilir; amaç yalnızca kayıt sayısı sınırını denemek."""
    return HEADER + "\n" + "x\n" * count


# ==========================================================================
# A) Kayıt sayısı sınırı: sınır değer analizi
# ==========================================================================

def test_tam_sinirdaki_kayit_sayisi_sinira_takilmaz(fleet):
    """Hedef: mutant 152 (len(rows) + 1 > MAX_ROWS) ve 154 (>=).

    Tam 100.000 kayıt sınırı aşmaz: satırlar yalnızca kendi hatalarıyla
    reddedilmeli, "En fazla ..." hatası çıkmamalı."""
    errors, total = csv_errors(rows_with_one_cell(MAX_ROWS), fleet)
    assert total == MAX_ROWS
    assert errors[0] == "2. satır: 4 sütun bekleniyor, 1 bulundu"


def test_siniri_bir_asan_kayit_sayisi_reddedilir(fleet):
    """Hedef: mutant 76, 155 (RowError(1, ...)) ve 156 (mesaj metni)."""
    errors, total = csv_errors(rows_with_one_cell(MAX_ROWS + 1), fleet)
    assert errors == ["En fazla 100000 kayıt yüklenebilir."]
    assert total == 1


# ==========================================================================
# B) Hata mesajlarının tam metni
# ==========================================================================

def test_gecersiz_zaman_mesajinin_tam_metni():
    """Hedef: mutant 117. Mevcut testler mesajı yalnızca parça olarak kontrol ediyor."""
    with pytest.raises(ValueError) as info:
        parse_time("abc")
    assert str(info.value) == "geçersiz zaman 'abc' (beklenen biçim SS:DD:ss)"


def test_gecersiz_zaman_satir_mesajinin_tam_metni(fleet):
    """Hedef: mutant 117 (kullanıcıya giden satır numaralı biçim)."""
    errors, _ = csv_errors(make_csv(("B1", "S1", "25:00:00", t(9))), fleet)
    assert errors == ["2. satır: geçersiz zaman '25:00:00' (beklenen biçim SS:DD:ss)"]


def test_baslik_hatasi_mesajinin_tam_metni(fleet):
    """Hedef: mutant 149 ("XX,XX".join) ve 150 (expected = None)."""
    errors, total = csv_errors("otobus,sensor,baslangic\nB1,S1,00:00:02\n", fleet)
    assert errors == ["1. satır: başlık satırı 'otobus,sensor,baslangic,bitis' olmalı"]
    assert total == 1


# ==========================================================================
# B) Ayraç seçimi (Türkçe Excel ';' çıktısı)
# ==========================================================================

def test_ayrac_yalnizca_ilk_satira_gore_secilir(fleet):
    """Hedef: mutant 130 (ayracın bütün metne göre seçilmesi).

    Başlık ';' ile ayrılmış; bir veri satırında ondalık virgül var. Ayraç
    ilk satırdan seçilmeli, böylece hata o satırın zaman hücresinde çıkmalı."""
    text = "otobus;sensor;baslangic;bitis\nB1;S1;00:00:02;00:00:09,5\n"
    errors, _ = csv_errors(text, fleet)
    assert errors == ["2. satır: geçersiz zaman '00:00:09,5' (beklenen biçim SS:DD:ss)"]


@pytest.mark.xfail(
    strict=True,
    reason="BULGU-1: ';' ayraçlı dosya boş satırla başlarsa ayraç ',' seçiliyor ve "
           "dosya reddediliyor (README: boş satırlar yok sayılır, Excel ';' desteklenir). "
           "Düzeltme sonrası bu işaret kaldırılmalı.",
)
def test_bos_satirla_baslayan_noktali_virgullu_dosya(fleet):
    """Hedef: mutant 138 (and -> or). Beklenen sonuç gereksinimden türetilmiştir."""
    text = "\notobus;sensor;baslangic;bitis\nB1;S1;00:00:02;00:00:09\n"
    assert len(parse_csv(text, fleet)) == 1


# ==========================================================================
# B) API cevabındaki kural numarası
# ==========================================================================

def _upload(rows):
    response = client.post(
        "/api/analyze",
        files={"file": ("kesinti.csv", make_csv(*rows).encode("utf-8"), "text/csv")},
    )
    assert response.status_code == 200, response.text
    return response.json()["findings"]


def test_kural_numaralari_api_cevabinda():
    """Hedef: mutant 7 (istasyon 1 -> 2) ve 8 (otobüs 2 -> 3).

    README'deki karar tablosu: 1 istasyon, 2 otobüs, 3 sensör."""
    station = [(bus, s, t(2), t(9)) for bus in ("B1", "B2", "B3") for s in ALL]
    bus = [("B1", s, t(2), t(9)) for s in ALL]
    sensor = [("B1", "S1", t(2), t(9))]
    assert [(f["source"], f["rule"]) for f in _upload(station)] == [("istasyon", 1)]
    assert [(f["source"], f["rule"]) for f in _upload(bus)] == [("otobus", 2)]
    assert [(f["source"], f["rule"]) for f in _upload(sensor)] == [("sensor", 3)]
