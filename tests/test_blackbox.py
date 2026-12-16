"""Kara kutu testleri (Faz 4).

Beklenen sonuçlar koddan değil, README'deki gereksinimlerden türetilmiştir.
Testler sistemin dış arayüzü olan POST /api/analyze üzerinden çalışır.

Test kimlikleri docs/faz4_test_raporu.md içindeki kara kutu tablosuyla aynıdır:
    EP-xx  eşdeğer sınıf bölümleme
    SD-xx  sınır değer analizi
    KR-xx  karar tablosu
Gereksinim boşluğu (GB) olan durumlarda beklenen sonuç ekip kararıyla
belirlenmiştir (EP-10, EP-11, SD-12).
"""

import json

import pytest
from conftest import ROOT, make_csv, t

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

import main  # noqa: E402

client = TestClient(main.app, raise_server_exceptions=False)

FIVE_MB = 5 * 1024 * 1024
ALL = ("S1", "S2", "S3")


def upload(content, name="kesinti.csv"):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return client.post("/api/analyze", files={"file": (name, content, "text/csv")})


def rows_for(bus, sensors, start, end):
    """Bir otobüsün verilen sensörleri için aynı aralıkta kesinti satırları."""
    return [(bus, s, t(start), t(end)) for s in sensors]


def decisions(response):
    """Kararları zaman sırasına göre (başlangıç, bitiş, kaynak, otobüs, sensörler) olarak verir."""
    assert response.status_code == 200, response.text
    found = [
        (f["start_text"], f["end_text"], f["source"], f["bus"], tuple(f["sensors"]))
        for f in response.json()["findings"]
    ]
    return sorted(found, key=lambda d: (d[0], d[1], d[3] or ""))


def errors(response):
    assert response.status_code == 422, response.text
    return response.json()["errors"]


@pytest.fixture
def custom_fleet(tmp_path, monkeypatch):
    """Gerçek filo.json'a dokunmadan sunucuyu geçici bir filo dosyasına yönlendirir."""
    def _use(buses, sensors):
        path = tmp_path / "filo.json"
        path.write_text(json.dumps({"otobusler": buses, "sensorler": sensors}),
                        encoding="utf-8")
        monkeypatch.setattr(main, "FLEET_PATH", path)
    return _use


# ==========================================================================
# A) Eşdeğer sınıf bölümleme
# ==========================================================================

def test_ep01_ornek_dosyanin_tam_sonucu():
    content = (ROOT / "ornek.csv").read_bytes()
    response = upload(content, name="ornek.csv")
    assert decisions(response) == [
        ("00:00:01", "00:00:04", "sensor", "B2", ("S2",)),
        ("00:00:02", "00:00:05", "sensor", "B1", ("S1",)),
        ("00:00:05", "00:00:09", "otobus", "B1", ()),
        ("00:00:09", "00:00:10", "sensor", "B1", ("S2", "S3")),
        ("00:00:10", "00:00:12", "sensor", "B1", ("S2",)),
        ("00:00:20", "00:00:25", "istasyon", None, ()),
    ]
    assert response.json()["summary"] == {"istasyon": 1, "otobus": 1, "sensor": 4}
    assert response.json()["record_count"] == 13


def test_ep03_fazla_sutun():
    text = make_csv(("B1", "S1", t(2), t(9), "X"))
    assert errors(upload(text)) == ["2. satır: 4 sütun bekleniyor, 5 bulundu"]


def test_ep04_baslikta_eksik_sutun():
    text = "otobus,sensor,baslangic\nB1,S1,00:00:02\n"
    found = errors(upload(text))
    assert len(found) == 1
    assert found[0].startswith("1. satır: başlık satırı")


@pytest.mark.parametrize("bad_time", [
    "0:00:05", "00:00:5", "00:05", "00.00.05", "24:00:00", "00:60:00", "abc",
])
def test_ep07_hatali_zaman_bicimi(bad_time):
    text = make_csv(("B1", "S1", bad_time, "00:00:09"))
    found = errors(upload(text))
    assert len(found) == 1
    assert found[0].startswith("2. satır:")
    assert "geçersiz zaman" in found[0]


def test_ep09_tanimsiz_otobus_ve_sensor_birlikte_raporlanir():
    text = make_csv(("B9", "S1", t(2), t(9)), ("B1", "S9", t(2), t(9)))
    found = errors(upload(text))
    assert [e.split(".")[0] for e in found] == ["2", "3"]
    assert "B9" in found[0] and "S9" in found[1]


def test_ep10_ad_buyuk_kucuk_harf_duyarli():
    """Ekip kararı: adlar filo.json ile birebir (büyük/küçük harf dahil) aynı olmalı."""
    text = make_csv(("b1", "S1", t(2), t(9)), ("B1", "s1", t(2), t(9)))
    found = errors(upload(text))
    assert [e.split(".")[0] for e in found] == ["2", "3"]


def test_ep11_birebir_tekrarlanan_satir():
    """Ekip kararı: tekrarlanan satır 422; tekrarlanan satırın numarası mesajda olmalı."""
    text = make_csv(("B1", "S1", t(2), t(9)), ("B1", "S1", t(2), t(9)))
    found = errors(upload(text))
    assert len(found) == 1
    assert found[0].startswith("3. satır:")
    assert "2." in found[0]


def test_ep14_turkce_karakterli_cp1254_dosya():
    text = "otobus;sensor;baslangic;bitis\r\nÖ1;S1;00:00:02;00:00:09\r\n"
    raw = text.encode("cp1254")
    with pytest.raises(UnicodeDecodeError):
        raw.decode("utf-8")  # ön koşul: dosya gerçekten UTF-8 değil
    found = errors(upload(raw))
    assert found == ["2. satır: tanımsız otobüs 'Ö1'"]


def test_ep15_buyuk_harfli_uzanti_kabul_edilir():
    response = upload(make_csv(("B1", "S1", t(2), t(9))), name="KESINTI.CSV")
    assert response.status_code == 200


# ==========================================================================
# B) Sınır değer analizi
# ==========================================================================

def test_sd01_tek_saniyelik_kesinti():
    response = upload(make_csv(("B1", "S1", t(5), t(6))))
    assert decisions(response) == [("00:00:05", "00:00:06", "sensor", "B1", ("S1",))]


def test_sd03_ayni_saniyede_baslayip_biten_iki_kesinti():
    response = upload(make_csv(*rows_for("B1", ("S1", "S2"), 5, 9)))
    assert decisions(response) == [("00:00:05", "00:00:09", "sensor", "B1", ("S1", "S2"))]
    assert response.json()["findings"][0]["message"] == (
        "00:00:05–00:00:09 arası sorun B1 otobüsünün S1, S2 sensörlerinde."
    )


def test_sd04_bitis_ani_araliga_dahil_degil():
    rows = rows_for("B1", ("S1", "S2"), 0, 5) + rows_for("B1", ("S3",), 5, 9)
    found = decisions(upload(make_csv(*rows)))
    assert found == [
        ("00:00:00", "00:00:05", "sensor", "B1", ("S1", "S2")),
        ("00:00:05", "00:00:09", "sensor", "B1", ("S3",)),
    ]
    assert all(source != "otobus" for _, _, source, _, _ in found)


def test_sd06_otobus_kesintisi_sensor_kesintisinin_icinde():
    rows = rows_for("B1", ("S1",), 2, 12) + rows_for("B1", ("S2", "S3"), 5, 9)
    assert decisions(upload(make_csv(*rows))) == [
        ("00:00:02", "00:00:05", "sensor", "B1", ("S1",)),
        ("00:00:05", "00:00:09", "otobus", "B1", ()),
        ("00:00:09", "00:00:12", "sensor", "B1", ("S1",)),
    ]


def test_sd07_bir_otobus_haric_tum_filo_istasyon_degil():
    rows = (rows_for("B1", ALL, 2, 9) + rows_for("B2", ALL, 2, 9)
            + rows_for("B3", ("S1", "S2"), 2, 9))
    assert decisions(upload(make_csv(*rows))) == [
        ("00:00:02", "00:00:09", "otobus", "B1", ()),
        ("00:00:02", "00:00:09", "otobus", "B2", ()),
        ("00:00:02", "00:00:09", "sensor", "B3", ("S1", "S2")),
    ]


def test_sd08_istasyon_arizasinin_bitis_siniri():
    rows = (rows_for("B1", ALL, 5, 9) + rows_for("B2", ALL, 5, 9)
            + rows_for("B3", ("S1", "S2"), 5, 9) + rows_for("B3", ("S3",), 5, 8))
    assert decisions(upload(make_csv(*rows))) == [
        ("00:00:05", "00:00:08", "istasyon", None, ()),
        ("00:00:08", "00:00:09", "otobus", "B1", ()),
        ("00:00:08", "00:00:09", "otobus", "B2", ()),
        ("00:00:08", "00:00:09", "sensor", "B3", ("S1", "S2")),
    ]


def test_sd09_gunun_sinirlari():
    response = upload(make_csv(("B1", "S1", "00:00:00", "23:59:59")))
    assert decisions(response) == [("00:00:00", "23:59:59", "sensor", "B1", ("S1",))]


def _exactly(size):
    """Başlık satırı + boş satırlarla tam istenen boyutta geçerli CSV."""
    header = b"otobus,sensor,baslangic,bitis\n"
    return header + b"\n" * (size - len(header))


def test_sd10_tam_5_mb_kabul_edilir():
    content = _exactly(FIVE_MB)
    assert len(content) == FIVE_MB
    response = upload(content)
    assert response.status_code == 200
    assert response.json()["findings"] == []


def test_sd11_5_mb_arti_1_bayt_reddedilir():
    content = _exactly(FIVE_MB + 1)
    assert len(content) == FIVE_MB + 1
    assert upload(content).status_code == 413


def _bad_rows(count):
    return [("B9", "S1", t(2), t(9))] * count


def test_sd12a_20_hata_hepsi_gosterilir():
    body = upload(make_csv(*_bad_rows(20))).json()
    assert body["total_errors"] == 20
    assert len(body["errors"]) == 20


def test_sd12b_21_hata_toplam_kaybolmaz():
    """Ekip kararı: 21 hatada total_errors=21 dönmeli, hata sayısı bilgisi kaybolmamalı."""
    response = upload(make_csv(*_bad_rows(21)))
    body = response.json()
    assert response.status_code == 422
    assert body["total_errors"] == 21
    assert 1 <= len(body["errors"]) <= 21
    lines = [int(e.split(".")[0]) for e in body["errors"]]
    assert lines == sorted(lines) and lines[0] == 2


# ==========================================================================
# C) Karar tablosu
# ==========================================================================

@pytest.mark.parametrize("case_id, rows, expected_messages", [
    ("KR-01 tüm filo",
     [r for bus in ("B1", "B2", "B3") for r in rows_for(bus, ALL, 2, 9)],
     ["00:00:02–00:00:09 arası sorun ana istasyonda."]),
    ("KR-02 tek otobüs",
     rows_for("B2", ALL, 2, 9),
     ["00:00:02–00:00:09 arası sorun B2 otobüsünde."]),
    ("KR-05 tek sensör",
     rows_for("B3", ("S2",), 2, 9),
     ["00:00:02–00:00:09 arası sorun B3 otobüsünün S2 sensöründe."]),
    ("SD-05 kısmi çakışma",
     rows_for("B1", ("S1",), 2, 9) + rows_for("B1", ("S2", "S3"), 5, 9),
     ["00:00:02–00:00:05 arası sorun B1 otobüsünün S1 sensöründe.",
      "00:00:05–00:00:09 arası sorun B1 otobüsünde."]),
])
def test_karar_tablosu_mesajlari(case_id, rows, expected_messages):
    response = upload(make_csv(*rows))
    assert response.status_code == 200
    assert [f["message"] for f in response.json()["findings"]] == expected_messages


def test_kr03_iki_otobus_farkli_araliklarla():
    rows = rows_for("B1", ALL, 0, 10) + rows_for("B2", ALL, 5, 15)
    assert decisions(upload(make_csv(*rows))) == [
        ("00:00:00", "00:00:10", "otobus", "B1", ()),
        ("00:00:05", "00:00:15", "otobus", "B2", ()),
    ]


def test_kr04_ayni_anda_otobus_ve_sensor_arizasi():
    rows = rows_for("B1", ALL, 2, 6) + rows_for("B2", ("S1",), 2, 6)
    response = upload(make_csv(*rows))
    assert decisions(response) == [
        ("00:00:02", "00:00:06", "otobus", "B1", ()),
        ("00:00:02", "00:00:06", "sensor", "B2", ("S1",)),
    ]
    assert response.json()["summary"] == {"istasyon": 0, "otobus": 1, "sensor": 1}


def test_kr07_tek_otobuslu_filoda_otobus_karari(custom_fleet):
    custom_fleet(["B1"], ["S1", "S2"])
    response = upload(make_csv(*rows_for("B1", ("S1", "S2"), 2, 9)))
    assert [f["message"] for f in response.json()["findings"]] == [
        "00:00:02–00:00:09 arası sorun B1 otobüsünde."
    ]


def test_kr08_filoya_otobus_eklenince_kod_degismeden_calisir(custom_fleet):
    custom_fleet(["B1", "B2", "B3", "B4"], list(ALL))
    rows = [r for bus in ("B1", "B2", "B3") for r in rows_for(bus, ALL, 2, 9)]
    found = decisions(upload(make_csv(*rows)))
    assert found == [
        ("00:00:02", "00:00:09", "otobus", "B1", ()),
        ("00:00:02", "00:00:09", "otobus", "B2", ()),
        ("00:00:02", "00:00:09", "otobus", "B3", ()),
    ]
    assert client.get("/api/fleet").json()["otobusler"] == ["B1", "B2", "B3", "B4"]
