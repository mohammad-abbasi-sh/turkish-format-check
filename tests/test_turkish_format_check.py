"""Tests for turkish-format-check — every TFC rule with a positive and a
negative vector, fix round-trips, the four formatters, and the CLI.
Run: python3 -m pytest tests/test_turkish_format_check.py -q
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "skills" / "turkish-format-check" / "scripts"))
from turkish_format_check import (  # noqa: E402
    check, fix, format_date, format_money, format_number, format_phone,
)

HERE = Path(__file__).resolve().parent
TOOL = (HERE.parent / "skills" / "turkish-format-check" / "scripts"
        / "turkish_format_check.py")


def codes(text):
    return [f["code"] for f in check(text)]


def codes_of(text, code):
    return [f for f in check(text) if f["code"] == code]


# ---------------------------------------------------------------------------
# TFC-01 English decimal point
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["29.99", "Fiyat 29.99 lira.",
                                  "Pi sayısı 3.14.", "1,234.56 lira"])
def test_tfc01_positive(text):
    assert "TFC-01" in codes(text)


@pytest.mark.parametrize("text", ["29,99", "1.234,56", "11.12.2026",
                                  "2026-12-11", "1.234 lira",
                                  "Sürüm 2.0.1."])
def test_tfc01_negative(text):
    assert "TFC-01" not in codes(text)


def test_tfc01_fix():
    assert fix("29.99 lira") == "29,99 lira"
    assert fix("1,234.56 lira") == "1.234,56 lira"


# ---------------------------------------------------------------------------
# TFC-02 English thousands comma
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["1,234 kişi", "1,000,000 lira"])
def test_tfc02_positive(text):
    assert "TFC-02" in codes(text)


@pytest.mark.parametrize("text", ["1.234 kişi", "1,5", "29,99"])
def test_tfc02_negative(text):
    # "1,5" is a Turkish decimal; "29,99" has only two digits after the comma.
    assert "TFC-02" not in codes(text)


def test_tfc02_fix():
    assert fix("1,234 kişi geldi.") == "1.234 kişi geldi."


# ---------------------------------------------------------------------------
# TFC-03 currency before the amount
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["₺100", "₺29.99", "TL 100",
                                  "$100", "USD 29.99", "€100"])
def test_tfc03_positive(text):
    assert "TFC-03" in codes(text)


@pytest.mark.parametrize("text", ["100 ₺", "29,99 ₺", "100 TL",
                                  "29,99 €", "100 $"])
def test_tfc03_negative(text):
    assert "TFC-03" not in codes(text)


def test_tfc03_fix():
    assert fix("Fiyat ₺29.99.") == "Fiyat 29,99 ₺."
    assert fix("TL 100 ödedim.") == "100 ₺ ödedim."
    assert fix("$100 kazandım.") == "100 $ kazandım."


# ---------------------------------------------------------------------------
# TFC-04 US/English date
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["12/11/2026", "2026/12/11",
                                  "December 11, 2026", "Dec 11, 2026",
                                  "11 December 2026", "11 Dec 2026"])
def test_tfc04_positive(text):
    assert "TFC-04" in codes(text)


@pytest.mark.parametrize("text", ["11.12.2026", "2026-12-11",
                                  "11 Aralık 2026", "11 Ara 2026"])
def test_tfc04_negative(text):
    assert "TFC-04" not in codes(text)


def test_tfc04_fix():
    assert fix("Tarih 12/11/2026.") == "Tarih 11.12.2026."
    assert fix("December 11, 2026.") == "11.12.2026."
    assert fix("11 December 2026.") == "11 Aralık 2026."
    assert fix("11 Dec 2026.") == "11 Ara 2026."


# ---------------------------------------------------------------------------
# TFC-05 12-hour time
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["2:30 PM", "9:15 AM", "2.30 pm",
                                  "12:00 AM", "12:30 PM"])
def test_tfc05_positive(text):
    assert "TFC-05" in codes(text)


@pytest.mark.parametrize("text", ["14.30", "09.15", "14:30"])
def test_tfc05_negative(text):
    # "14:30" is TFC-07 (warning), not TFC-05.
    assert "TFC-05" not in codes(text)


def test_tfc05_fix():
    assert fix("Saat 2:30 PM.") == "Saat 14.30."
    assert fix("Saat 9:15 AM.") == "Saat 09.15."
    assert fix("Saat 12:00 AM.") == "Saat 00.00."
    assert fix("Saat 12:30 PM.") == "Saat 12.30."


# ---------------------------------------------------------------------------
# TFC-06 percent after the number
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["50%", "50 %", "% 50", "50‰",
                                  "% 25 indirim"])
def test_tfc06_positive(text):
    assert "TFC-06" in codes(text)


@pytest.mark.parametrize("text", ["%50", "%25", "‰50", "yüzde 50"])
def test_tfc06_negative(text):
    assert "TFC-06" not in codes(text)


def test_tfc06_fix():
    assert fix("50% indirim.") == "%50 indirim."
    assert fix("% 50 indirim.") == "%50 indirim."
    assert fix("50‰ zam.") == "‰50 zam."


# ---------------------------------------------------------------------------
# TFC-07 time with a colon (warning)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["Saat 14:30.", "Toplantı 09:15."])
def test_tfc07_positive(text):
    assert "TFC-07" in codes(text)
    assert codes_of(text, "TFC-07")[0]["severity"] == "warning"


@pytest.mark.parametrize("text", ["Saat 14.30.", "12:30:45", "2:30 PM"])
def test_tfc07_negative(text):
    assert "TFC-07" not in codes(text)


def test_tfc07_fix():
    assert fix("Saat 14:30.") == "Saat 14.30."


# ---------------------------------------------------------------------------
# TFC-08 US-style phone
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["(532) 123-4567",
                                  "0 (532) 123-4567",
                                  "+90-532-123-45-67",
                                  "0532-123-45-67"])
def test_tfc08_positive(text):
    assert "TFC-08" in codes(text)


@pytest.mark.parametrize("text", ["+90 532 123 45 67", "0532 123 45 67",
                                  "0212 123 45 67"])
def test_tfc08_negative(text):
    assert "TFC-08" not in codes(text)


def test_tfc08_fix():
    assert fix("Ara: (532) 123-4567.") == "Ara: +90 532 123 45 67."
    assert fix("Ara: 0 (532) 123-4567.") == "Ara: 0532 123 45 67."
    assert fix("Ara: +90-532-123-45-67.") == "Ara: +90 532 123 45 67."


# ---------------------------------------------------------------------------
# TFC-09 postal code after the city (warning)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["İstanbul, 34000", "Ankara 06000.",
                                  "İzmir, 35000"])
def test_tfc09_positive(text):
    assert "TFC-09" in codes(text)
    assert codes_of(text, "TFC-09")[0]["severity"] == "warning"


@pytest.mark.parametrize("text", ["34000 İstanbul", "06000 Ankara",
                                  "İstanbul, 34000 kişi geldi."])
def test_tfc09_negative(text):
    assert "TFC-09" not in codes(text)


def test_tfc09_fix():
    assert fix("Adres: İstanbul, 34000.") == "Adres: 34000 İstanbul."


# ---------------------------------------------------------------------------
# TFC-10 ASCII İ/ı substitutes (warning)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["Istanbul", "Izmir", "Isik", "Iyi",
                                  "Inonu", "Ibrahim", "ISTANBUL",
                                  "istanbul", "izmir", "Iskenderun"])
def test_tfc10_positive(text):
    assert "TFC-10" in codes(text)
    assert codes_of(text, "TFC-10")[0]["severity"] == "warning"


@pytest.mark.parametrize("text", ["İstanbul", "İzmir", "Işık", "İyi",
                                  "iyi", "ipek", "Isparta", "Irmak"])
def test_tfc10_negative(text):
    # "iyi"/"ipek" lowercase are correct; Isparta/Irmak take dotless I.
    assert "TFC-10" not in codes(text)


def test_tfc10_fix():
    assert fix("Istanbul güzel.") == "İstanbul güzel."
    assert fix("ISTANBUL") == "İSTANBUL"
    assert fix("Isik yok.") == "Işık yok."
    assert fix("Iyi günler.") == "İyi günler."
    assert fix("istanbul") == "İstanbul"


# ---------------------------------------------------------------------------
# TFC-11 English month/weekday names
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["November", "December", "Monday",
                                  "January", "March", "May", "Friday"])
def test_tfc11_positive(text):
    assert "TFC-11" in codes(text)


@pytest.mark.parametrize("text", ["Kasım", "Aralık", "Pazartesi",
                                  "Ocak", "Mart", "Mayıs", "Cuma"])
def test_tfc11_negative(text):
    assert "TFC-11" not in codes(text)


def test_tfc11_fix():
    assert fix("November ayında.") == "Kasım ayında."
    assert fix("Monday günü.") == "Pazartesi günü."
    assert fix("OCTOBER") == "EKİM"
    assert fix("may") == "mayıs"


# ---------------------------------------------------------------------------
# TFC-12 English ordinals
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["1st", "2nd", "3rd", "21st"])
def test_tfc12_positive(text):
    assert "TFC-12" in codes(text)


@pytest.mark.parametrize("text", ["1.", "2.", "21."])
def test_tfc12_negative(text):
    assert "TFC-12" not in codes(text)


def test_tfc12_fix():
    assert fix("1st kat.") == "1. kat."
    assert fix("3rd sırada.") == "3. sırada."


# ---------------------------------------------------------------------------
# TFC-13 straight double quotes (warning)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ['"Merhaba" dedi.', '"Kitap"'])
def test_tfc13_positive(text):
    assert "TFC-13" in codes(text)
    assert codes_of(text, "TFC-13")[0]["severity"] == "warning"


@pytest.mark.parametrize("text", ["“Merhaba” dedi.", "Tek bir \" var."])
def test_tfc13_negative(text):
    assert "TFC-13" not in codes(text)


def test_tfc13_fix():
    assert fix('"Merhaba" dedi.') == "“Merhaba” dedi."


# ---------------------------------------------------------------------------
# TFC-14 missing space before unit
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["20°C", "10km", "5kg", "3m", "250ml"])
def test_tfc14_positive(text):
    assert "TFC-14" in codes(text)


@pytest.mark.parametrize("text", ["20 °C", "10 km", "5 kg", "15min",
                                  "5G şebeke"])
def test_tfc14_negative(text):
    assert "TFC-14" not in codes(text)


def test_tfc14_fix():
    assert fix("Sıcaklık 20°C.") == "Sıcaklık 20 °C."
    assert fix("10km yürüdüm.") == "10 km yürüdüm."


# ---------------------------------------------------------------------------
# TFC-15 ungrouped thousands (warning)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text", ["1500000 lira", "1250 TL",
                                  "10000 kişi", "5000 adet"])
def test_tfc15_positive(text):
    assert "TFC-15" in codes(text)
    assert codes_of(text, "TFC-15")[0]["severity"] == "warning"


@pytest.mark.parametrize("text", ["1.500.000 lira", "1.250 TL",
                                  "2026 yılında", "1000"])
def test_tfc15_negative(text):
    assert "TFC-15" not in codes(text)


def test_tfc15_fix():
    assert fix("1500000 lira.") == "1.500.000 lira."
    assert fix("1250 TL ödedim.") == "1.250 TL ödedim."


# ---------------------------------------------------------------------------
# Composite cases and fix round-trips
# ---------------------------------------------------------------------------

def test_composite_currency_and_decimal():
    # One finding only: TFC-03 claims the whole amount.
    text = "Fiyat ₺29.99."
    assert codes(text) == ["TFC-03"]
    assert fix(text) == "Fiyat 29,99 ₺."


def test_composite_date_and_month():
    text = "December 11, 2026."
    assert codes(text) == ["TFC-04"]
    assert fix(text) == "11.12.2026."


def test_fix_round_trip_everything():
    broken = ("Fiyat ₺29.99, 1,234 kişi, 12/11/2026 saat 2:30 PM, "
              "50% indirim, Istanbul, November, 1st kat, 20°C, "
              '"Merhaba", 1500000 lira.')
    fixed = fix(broken)
    assert check(fixed) == []
    assert fixed == ("Fiyat 29,99 ₺, 1.234 kişi, 11.12.2026 saat 14.30, "
                     "%50 indirim, İstanbul, Kasım, 1. kat, 20 °C, "
                     "“Merhaba”, 1.500.000 lira.")


def test_fix_is_idempotent():
    text = "Fiyat 29,99 ₺, 11.12.2026 saat 14.30, %50 indirim."
    assert fix(text) == text


def test_clean_turkish_text_is_clean():
    text = ("Fiyat 29,99 ₺. Tarih 11.12.2026, saat 14.30. "
            "%50 indirim, 1.234 kişi, 1.500.000 lira. İstanbul, Kasım, "
            "11 Aralık 2026 Pazartesi. Sıcaklık 20 °C. 34000 İstanbul.")
    assert check(text) == []


def test_finding_fields():
    found = check("Fiyat 29.99 lira.")
    assert len(found) == 1
    f = found[0]
    assert f["code"] == "TFC-01"
    assert f["severity"] == "error"
    assert f["span"] == [f["start"], f["end"]]
    assert f["fix"] == "29,99"
    assert f["start"] == 6 and f["end"] == 11


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("value,expected", [
    (1234.56, "1.234,56"), (1000, "1.000"), (29.99, "29,99"),
    (0, "0"), (-1234.5, "-1.234,5"), ("1234567.89", "1.234.567,89"),
])
def test_format_number(value, expected):
    assert format_number(value) == expected


def test_format_number_errors():
    with pytest.raises(ValueError):
        format_number("abc")
    with pytest.raises(ValueError):
        format_number(True)


@pytest.mark.parametrize("value,currency,expected", [
    (29.99, "TRY", "29,99 ₺"), (29.99, "TL", "29,99 ₺"),
    (29.99, "USD", "29,99 $"), (29.99, "EUR", "29,99 €"),
    (100, "TRY", "100,00 ₺"), (29.995, "TRY", "30,00 ₺"),
])
def test_format_money(value, currency, expected):
    assert format_money(value, currency) == expected


@pytest.mark.parametrize("value,expected", [
    ("2026-12-11", "11.12.2026"), ("11.12.2026", "11.12.2026"),
    (date(2026, 12, 11), "11.12.2026"),
])
def test_format_date(value, expected):
    assert format_date(value) == expected


def test_format_date_long():
    assert format_date("2026-12-11", long=True) == "11 Aralık 2026"
    assert format_date("1923-10-29", long=True) == "29 Ekim 1923"


def test_format_date_rejects_slash():
    with pytest.raises(ValueError):
        format_date("12/11/2026")


@pytest.mark.parametrize("value,expected", [
    ("+905321234567", "+90 532 123 45 67"),
    ("00905321234567", "+90 532 123 45 67"),
    ("05321234567", "0532 123 45 67"),
    ("5321234567", "+90 532 123 45 67"),
    ("+90 532 123 45 67", "+90 532 123 45 67"),
    ("02121234567", "0212 123 45 67"),
])
def test_format_phone(value, expected):
    assert format_phone(value) == expected


def test_format_phone_errors():
    with pytest.raises(ValueError):
        format_phone("123")
    with pytest.raises(ValueError):
        format_phone("+491512345678")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _run_cli(*args, input_text=None):
    return subprocess.run(
        [sys.executable, str(TOOL), *args],
        input=input_text, capture_output=True, text=True, timeout=60)


def test_cli_check_clean_exit_0(tmp_path):
    f = tmp_path / "clean.txt"
    f.write_text("Fiyat 29,99 ₺.", encoding="utf-8")
    proc = _run_cli("check", str(f))
    assert proc.returncode == 0
    assert "OK" in proc.stdout


def test_cli_check_errors_exit_1(tmp_path):
    f = tmp_path / "bad.txt"
    f.write_text("Fiyat 29.99 lira.", encoding="utf-8")
    proc = _run_cli("check", str(f))
    assert proc.returncode == 1
    assert "TFC-01" in proc.stdout
    assert "1 error(s), 0 warning(s)." in proc.stdout


def test_cli_check_json(tmp_path):
    f = tmp_path / "bad.txt"
    f.write_text("Fiyat 29.99 lira.", encoding="utf-8")
    proc = _run_cli("check", "--json", str(f))
    assert proc.returncode == 1
    data = json.loads(proc.stdout)
    assert data["errors"] == 1
    assert data["findings"][0]["code"] == "TFC-01"


def test_cli_check_warnings_only_exit_0(tmp_path):
    f = tmp_path / "warn.txt"
    f.write_text("Saat 14:30.", encoding="utf-8")
    proc = _run_cli("check", str(f))
    assert proc.returncode == 0  # warnings do not fail without --strict
    proc = _run_cli("check", "--strict", str(f))
    assert proc.returncode == 1


def test_cli_check_stdin():
    proc = _run_cli("check", "-", input_text="Fiyat 29.99 lira.")
    assert proc.returncode == 1
    assert "TFC-01" in proc.stdout


def test_cli_fix(tmp_path):
    f = tmp_path / "bad.txt"
    f.write_text("Fiyat 29.99 lira.", encoding="utf-8")
    proc = _run_cli("fix", str(f))
    assert proc.returncode == 0
    assert proc.stdout.strip() == "Fiyat 29,99 lira."


def test_cli_formatters():
    assert _run_cli("format-number", "1234.56").stdout.strip() == "1.234,56"
    assert _run_cli("format-money", "29.99").stdout.strip() == "29,99 ₺"
    assert _run_cli("format-money", "29.99", "USD").stdout.strip() == "29,99 $"
    assert _run_cli("format-date", "2026-12-11").stdout.strip() == "11.12.2026"
    assert _run_cli("format-date", "2026-12-11",
                    "--long").stdout.strip() == "11 Aralık 2026"
    assert _run_cli("format-phone",
                    "+905321234567").stdout.strip() == "+90 532 123 45 67"


def test_cli_missing_file():
    proc = _run_cli("check", "/nonexistent/file.txt")
    assert proc.returncode == 2


def test_cli_version():
    proc = _run_cli("--version")
    assert proc.returncode == 0
    assert "turkish-format-check" in proc.stdout


# ---------------------------------------------------------------------------
# Fixtures: end to end
# ---------------------------------------------------------------------------

def test_fixture_broken():
    text = (HERE / "fixtures" / "sample-tr.txt").read_text(encoding="utf-8")
    found = check(text)
    assert len(found) == 8
    assert sorted({f["code"] for f in found}) == [
        "TFC-03", "TFC-04", "TFC-05", "TFC-06", "TFC-08", "TFC-10",
        "TFC-11", "TFC-14"]
    assert fix(text).strip() == (
        "Fiyat 29,99 ₺. Toplantı 11.12.2026 saat 14.30, İstanbul'da. "
        "Kasım ayında 10 km yol, %50 indirim. Ara: +90 532 123 45 67.").strip()


def test_fixture_clean():
    text = (HERE / "fixtures" / "sample-clean-tr.txt").read_text(
        encoding="utf-8")
    assert check(text) == []
