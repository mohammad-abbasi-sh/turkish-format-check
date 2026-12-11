#!/usr/bin/env python3
"""turkish-format-check — catch English-style formatting inside Turkish text.

Zero-dependency (Python standard library only). One deterministic checker
for the formatting mistakes agents make when they write Turkish the way
they write English: English decimals (29.99), US dates (12/11/2026),
12-hour times (2:30 PM), currency before the amount (₺100), percent
after the number (50% instead of %50), colon times (14:30 instead of
14.30), ASCII substitutes for İ/ı (Istanbul instead of İstanbul),
English month names (November instead of Kasım), straight quotes
("..."), missing spaces before units (20°C) — 15 rules (TFC-01..TFC-15),
each with an automatic fix.

Public API:
    check(text) -> list of findings
        {"code", "message", "severity", "start", "end", "span", "fix"}
        severity is "error" or "warning"; "fix" is the replacement text
        for text[start:end] (None when no safe automatic fix exists).
    fix(text) -> fixed text (applies fixes, re-checks, repeats until
        clean or the text stops changing)
    format_number(value)  -> "1.234,56"
    format_money(value, currency="TRY") -> "29,99 ₺"
    format_date(value, long=False) -> "11.12.2026" / "11 Aralık 2026"
    format_phone(value) -> "+90 532 123 45 67"

CLI:
    check [--json] [--strict] [file|-]     exit 0 clean, 1 errors found
                                            (warnings fail only with
                                            --strict), 2 usage error
    fix [file|-]                            print the fixed text
    format-number VALUE
    format-money VALUE [CURRENCY]
    format-date VALUE [--long]
    format-phone VALUE

Rules (see skills/turkish-format-check/references/formatting-rules.md
for the reasoning behind each one):
    TFC-01 English decimal point      29.99 -> 29,99 (error)
    TFC-02 English thousands comma    1,234 -> 1.234 (error)
    TFC-03 currency before amount     ₺100 / TL 100 -> 100 ₺ (error)
    TFC-04 US/English date            12/11/2026 / December 11, 2026
                                       -> 11.12.2026 (error)
    TFC-05 12-hour time               2:30 PM -> 14.30 (error)
    TFC-06 percent after the number   50% / % 50 -> %50 (error)
    TFC-07 time with a colon          14:30 -> 14.30 (warning, TDK)
    TFC-08 US-style phone             (532) 123-4567 -> +90 532 123 45 67
                                       (error)
    TFC-09 postal code after the city İstanbul, 34000 -> 34000 İstanbul
                                       (warning)
    TFC-10 ASCII İ/ı substitutes      Istanbul / Isik / Iyi
                                       -> İstanbul / Işık / İyi (warning)
    TFC-11 English month/weekday      November / Monday
                                       -> Kasım / Pazartesi (error)
    TFC-12 English ordinals           1st -> 1. (error)
    TFC-13 straight double quotes     "..." -> “...” (warning)
    TFC-14 missing space before unit  20°C -> 20 °C (error)
    TFC-15 ungrouped thousands        1500000 lira -> 1.500.000 lira
                                       (warning)

Deliberate non-flags: ISO dates (2026-12-11) are fine in code and
prose; Turkish dates (11.12.2026) and Turkish numbers (1.234,56) are
never flagged; "100 TL" (currency after the amount) is correct and
never flagged; the day in a long Turkish date takes no dot
("11 Aralık 2026", not "11. Aralık 2026").
"""
import argparse
import json
import re
import sys
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

VERSION = "0.1.0"

# ---------------------------------------------------------------------------
# Shared tables
# ---------------------------------------------------------------------------

TR_MONTHS = [
    "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
    "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
]

TR_WEEKDAYS = [
    "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma",
    "Cumartesi", "Pazar",
]

# English month name -> (Turkish name, month number). All twelve differ
# from Turkish, so all twelve are flagged by TFC-11.
EN_MONTHS = {
    "january": ("Ocak", 1), "february": ("Şubat", 2),
    "march": ("Mart", 3), "april": ("Nisan", 4), "may": ("Mayıs", 5),
    "june": ("Haziran", 6), "july": ("Temmuz", 7),
    "august": ("Ağustos", 8), "september": ("Eylül", 9),
    "october": ("Ekim", 10), "november": ("Kasım", 11),
    "december": ("Aralık", 12),
}
EN_MONTH_ABBR = {
    "jan": 1, "feb": 2, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
# "mar" is the Turkish abbreviation of Mart too, so it is never flagged.
ALL_EN_MONTHS = {**{k: v[1] for k, v in EN_MONTHS.items()},
                 **EN_MONTH_ABBR}
TR_MONTH_ABBR = {
    1: "Oca", 2: "Şub", 3: "Mar", 4: "Nis", 5: "May", 6: "Haz",
    7: "Tem", 8: "Ağu", 9: "Eyl", 10: "Eki", 11: "Kas", 12: "Ara",
}

EN_WEEKDAYS = {
    "monday": "Pazartesi", "tuesday": "Salı",
    "wednesday": "Çarşamba", "thursday": "Perşembe",
    "friday": "Cuma", "saturday": "Cumartesi", "sunday": "Pazar",
}

# ASCII form (lowercase key) -> (correct Turkish form, is_proper_noun).
# Only words whose ASCII spelling is unambiguously wrong are listed:
# proper nouns (Istanbul, Izmir, ...) plus the common words isik/iyi/ipek
# where the ASCII "I" stands for a dotted İ or a dotless ı. "iyi" and
# "ipek" in lowercase are already correct and are never flagged — the
# rule only fires on the capital-I forms (Iyi, Ipek) or on a lowercase
# proper noun (istanbul). TFC-10 is a warning: ASCII contexts such as
# URLs, e-mail addresses and code legitimately use these spellings.
ASCII_SUBSTITUTES = {
    "istanbul": ("İstanbul", True),
    "izmir": ("İzmir", True),
    "isik": ("ışık", False),
    "iyi": ("iyi", False),
    "ipek": ("ipek", False),
    "inonu": ("İnönü", True),
    "ibrahim": ("İbrahim", True),
    "iskenderun": ("İskenderun", True),
    "ismet": ("İsmet", True),
    "ilker": ("İlker", True),
    "ismail": ("İsmail", True),
    "irem": ("İrem", True),
}

# Major single-word Turkish cities, for the postal-code rule (TFC-09).
TR_CITIES = [
    "İstanbul", "Ankara", "İzmir", "Bursa", "Antalya", "Adana",
    "Konya", "Gaziantep", "Mersin", "Diyarbakır", "Kayseri",
    "Eskişehir", "Samsun", "Denizli", "Trabzon", "Malatya",
    "Erzurum", "Van", "Batman", "Elazığ", "Sivas", "Manisa",
    "Balıkesir", "Aydın", "Muğla", "Tekirdağ", "Çanakkale",
    "Edirne", "Isparta", "Bolu", "Sakarya", "Kocaeli", "Ordu",
    "Rize", "Hatay", "Mardin", "Şanlıurfa", "Kütahya", "Uşak",
    "Aksaray", "Yozgat", "Çorum", "Tokat", "Giresun", "Kars",
    "Ağrı", "Muş", "Siirt", "Kilis", "Osmaniye", "Burdur",
    "Bilecik", "Düzce", "Zonguldak", "Bartın", "Karabük",
    "Kastamonu", "Sinop", "Çankırı", "Kırşehir", "Nevşehir",
    "Yalova", "Kırklareli", "Niğde", "Karaman", "Kırıkkale",
    "Amasya", "Artvin", "Bitlis", "Hakkari", "Şırnak",
]

CURRENCY_SYMBOLS = {"TRY": "₺", "TL": "₺", "USD": "$", "EUR": "€",
                    "GBP": "£"}

UNITS = ("°C", "km", "cm", "mm", "mg", "ml", "kg", "g", "m", "l")

# Words after which an ungrouped 4-7 digit number is a count or an
# amount (TFC-15): TDK groups four-or-more-digit numbers in threes.
COUNT_WORDS = ("TL", "₺", "lira", "liraya", "liranın", "kişi", "adet",
               "kilogram", "km", "metre", "sayfa")


# ---------------------------------------------------------------------------
# Turkish-aware case helpers (Python's str.upper() maps "i" to "I";
# Turkish needs "i" to "İ" and "ı" to "I").
# ---------------------------------------------------------------------------

_TR_UPPER = {"i": "İ", "ı": "I"}


def _tr_upper(text):
    return "".join(_TR_UPPER.get(ch, ch.upper()) for ch in text)


def _tr_title(text):
    if not text:
        return text
    return _TR_UPPER.get(text[0], text[0].upper()) + text[1:]


def _preserve_case(original, replacement):
    """Apply the original word's capitalisation to the replacement,
    with Turkish i/ı rules."""
    if original.isupper():
        return _tr_upper(replacement)
    if original[:1].isupper():
        return _tr_title(replacement)
    return replacement


# ---------------------------------------------------------------------------
# Formatters
# ---------------------------------------------------------------------------

def _group_thousands(int_part):
    """Group an integer string in threes with dots: 1234567 -> 1.234.567."""
    out = []
    while len(int_part) > 3:
        out.append(int_part[-3:])
        int_part = int_part[:-3]
    out.append(int_part)
    return ".".join(reversed(out))


def format_number(value):
    """Format a number the Turkish way: 1234.56 -> "1.234,56".

    Accepts int, float or a numeric string with a "." decimal point.
    The fractional part is preserved as given (1234.5 -> "1.234,5").
    Negative numbers keep their sign; zero formats as "0".
    """
    if isinstance(value, bool):
        raise ValueError("format_number needs a number, got a boolean")
    if isinstance(value, Decimal):
        text = format(value, "f")
    elif isinstance(value, (int, float)):
        text = repr(value)
    elif isinstance(value, str):
        text = value.strip()
    else:
        raise ValueError("format_number needs a number, got %r" % (value,))
    if not re.fullmatch(r"[+-]?(\d+(\.\d+)?|\.\d+)", text):
        raise ValueError("not a number: %r" % (value,))
    sign = ""
    if text.startswith(("+", "-")):
        sign, text = text[0], text[1:]
        if sign == "+":
            sign = ""
    if "." in text:
        int_part, frac_part = text.split(".", 1)
    else:
        int_part, frac_part = text, ""
    int_part = int_part.lstrip("0") or "0"
    grouped = _group_thousands(int_part)
    if frac_part:
        return "%s%s,%s" % (sign, grouped, frac_part)
    return "%s%s" % (sign, grouped)


def format_money(value, currency="TRY"):
    """Format money the Turkish way: 29.99 TRY -> "29,99 ₺".

    Always two decimals (rounded half-up). The currency symbol goes
    after the amount, separated by a space (TDK).
    """
    try:
        amount = Decimal(str(value))
    except Exception:
        raise ValueError("not a number: %r" % (value,))
    symbol = CURRENCY_SYMBOLS.get(str(currency).upper(), str(currency))
    rounded = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    text = format_number(rounded)
    return "%s %s" % (text, symbol)


def _parse_date(value):
    """Accept a date/datetime, "2026-12-11" or "11.12.2026".

    Slash dates are deliberately NOT accepted: "12/11/2026" is
    ambiguous (US month-first vs Turkish day-first), and this tool
    reads slash dates as US dates when checking (TFC-04).
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        text = value.strip()
        for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                continue
    raise ValueError("not a date (use YYYY-MM-DD or DD.MM.YYYY): %r"
                     % (value,))


def format_date(value, long=False):
    """Format a date the Turkish way: 2026-12-11 -> "11.12.2026".

    With long=True: "11 Aralık 2026" — no dot after the day number
    when the month is written out (TDK).
    """
    d = _parse_date(value)
    if long:
        return "%d %s %d" % (d.day, TR_MONTHS[d.month - 1], d.year)
    return "%02d.%02d.%d" % (d.day, d.month, d.year)


def format_phone(value):
    """Format a Turkish phone number: +905321234567 -> "+90 532 123 45 67".

    Turkish national numbers are 10 digits (3-digit area code +
    7-digit subscriber, grouped 3-2-2). Input with a leading 0 keeps
    the 0-form ("0532 123 45 67"); +90/0090 input keeps "+90 ...".
    """
    text = re.sub(r"[\s().-]", "", str(value).strip())
    country = None
    if text.startswith("+90"):
        country, national = "+90", text[3:]
    elif text.startswith("0090"):
        country, national = "+90", text[4:]
    elif text.startswith("90") and len(text) == 12:
        country, national = "+90", text[2:]
    elif text.startswith("0"):
        country, national = None, text[1:]
    elif len(text) == 10 and text[0] in "25":
        country, national = "+90", text
    else:
        raise ValueError("not a Turkish phone number: %r" % (value,))
    if not national.isdigit() or len(national) != 10:
        raise ValueError("not a Turkish phone number: %r" % (value,))
    area, rest = national[:3], national[3:]
    grouped = "%s %s %s" % (rest[:3], rest[3:5], rest[5:])
    if country:
        return "%s %s %s" % (country, area, grouped)
    return "0%s %s" % (area, grouped)


# ---------------------------------------------------------------------------
# Checker
# ---------------------------------------------------------------------------

def _finding(code, message, severity, start, end, fix):
    return {"code": code, "message": message, "severity": severity,
            "start": start, "end": end, "span": [start, end], "fix": fix}


def _en_number_to_tr(matched):
    """Convert an English-format number to Turkish: 1,234.56 -> 1.234,56."""
    text = matched.replace(",", "")
    if "." in text:
        int_part, frac = text.split(".", 1)
    else:
        int_part, frac = text, ""
    grouped = _group_thousands(int_part.lstrip("0") or "0")
    return "%s,%s" % (grouped, frac) if frac else grouped


# -- individual rules; each appends findings, skipping spans already taken
#    by an earlier (larger / composite) rule, so one piece of text is
#    never reported twice.

def _rule_currency(text, findings, taken):
    # ₺100 / TL 100 / $100 / USD 100 / €100 -> 100 ₺ / 100 $ / 100 €
    # (also fixes the decimal inside the amount in the same step).
    pat = re.compile(r"(₺|TL|\$|USD|€|EUR)\s?(\d[\d,]*\.?\d*)")
    for m in pat.finditer(text):
        sym, amount = m.group(1), m.group(2)
        fixed_amount = _en_number_to_tr(amount)
        symbol = CURRENCY_SYMBOLS.get(sym, sym)
        findings.append(_finding(
            "TFC-03", "Currency symbol before the amount: %r -> %r"
            % (m.group(0), "%s %s" % (fixed_amount, symbol)),
            "error", m.start(), m.end(),
            "%s %s" % (fixed_amount, symbol)))
        taken.append((m.start(), m.end()))


def _rule_us_date(text, findings, taken):
    def _emit(m, day, month, year):
        fixed = "%02d.%02d.%d" % (day, month, year)
        findings.append(_finding(
            "TFC-04", "US/English date: %r -> %r" % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))

    # Slash dates are read as US month-first (see formatting-rules.md).
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text):
        month, day, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            _emit(m, day, month, year)
    for m in re.finditer(r"\b(\d{4})/(\d{1,2})/(\d{1,2})\b", text):
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= month <= 12 and 1 <= day <= 31:
            _emit(m, day, month, year)
    month_names = "|".join(sorted(ALL_EN_MONTHS, key=len, reverse=True))
    pat = re.compile(r"\b(%s)\.?\s+(\d{1,2}),\s*(\d{4})\b"
                     % month_names, re.IGNORECASE)
    for m in pat.finditer(text):
        month = ALL_EN_MONTHS[m.group(1).lower().rstrip(".")]
        day, year = int(m.group(2)), int(m.group(3))
        if 1 <= day <= 31:
            _emit(m, day, month, year)


def _rule_day_month(text, findings, taken):
    # 11 December 2026 / 11 Dec 2026 -> 11 Aralık 2026 / 11 Ara 2026.
    # Turkish long dates take NO dot after the day number (TDK).
    en = "|".join(sorted(EN_MONTHS, key=len, reverse=True))
    en_abbr = "|".join(sorted(EN_MONTH_ABBR, key=len, reverse=True))
    pat = re.compile(r"\b(\d{1,2})\s+(%s|%s)\s+(\d{4})\b"
                     % (en, en_abbr), re.IGNORECASE)
    for m in pat.finditer(text):
        day, month_word, year = int(m.group(1)), m.group(2), m.group(3)
        key = month_word.lower().rstrip(".")
        if key in EN_MONTHS:
            fixed_month = EN_MONTHS[key][0]
        else:
            fixed_month = TR_MONTH_ABBR[EN_MONTH_ABBR[key]]
        fixed = "%d %s %s" % (day, fixed_month, year)
        findings.append(_finding(
            "TFC-04", "English month in a long date: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_phone(text, findings, taken):
    def _emit(m, fixed):
        findings.append(_finding(
            "TFC-08", "US-style phone number: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))

    pat = re.compile(r"(?<!\d)(0\s*)?\((5\d{2})\)\s*(\d{3})[- ](\d{4})\b")
    for m in pat.finditer(text):
        area, first3, last4 = m.group(2), m.group(3), m.group(4)
        rest = "%s %s %s" % (first3, last4[:2], last4[2:])
        fixed = ("0%s %s" % (area, rest)) if m.group(1) \
            else ("+90 %s %s" % (area, rest))
        _emit(m, fixed)
    for m in re.finditer(r"\+90(?:-\d+){2,}", text):
        _emit(m, m.group(0).replace("-", " "))
    for m in re.finditer(r"\b0\d{3}-\d[\d\s-]*\d\b", text):
        _emit(m, m.group(0).replace("-", " "))


def _rule_postal(text, findings, taken):
    cities = "|".join(sorted(TR_CITIES, key=len, reverse=True))
    pat = re.compile(r"\b(%s),?\s+(\d{5})(?=[.,;\n]|$)" % cities)
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        fixed = "%s %s" % (m.group(2), m.group(1))
        findings.append(_finding(
            "TFC-09", "Postal code after the city: %r -> %r"
            % (m.group(0), fixed),
            "warning", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_unit(text, findings, taken):
    pat = re.compile(r"(\d+(?:[.,]\d+)?)(%s)\b" % "|".join(
        re.escape(u) for u in UNITS))
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        fixed = "%s %s" % (m.group(1), m.group(2))
        findings.append(_finding(
            "TFC-14", "Missing space before unit: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_time12(text, findings, taken):
    # The trailing dot after "M" is consumed only as part of "P.M."
    # (with a dot after the letter) — never as the sentence period
    # in "2:30 PM.".
    pat = re.compile(r"\b(\d{1,2})[:.](\d{2})\s*([AaPp])(?:\.([Mm])\.?|([Mm]))")
    for m in pat.finditer(text):
        hour, minute, ampm = int(m.group(1)), m.group(2), m.group(3).upper()
        if not (1 <= hour <= 12 and 0 <= int(minute) <= 59):
            continue
        if ampm == "A":
            hour24 = 0 if hour == 12 else hour
        else:
            hour24 = 12 if hour == 12 else hour + 12
        fixed = "%02d.%s" % (hour24, minute)
        findings.append(_finding(
            "TFC-05", "12-hour time: %r -> %r" % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_colon_time(text, findings, taken):
    # 14:30 -> 14.30. TDK: a colon between hour and minute is a
    # spelling error in written Turkish; the dot is correct.
    # Screens show colons, so this is a warning, not an error.
    pat = re.compile(r"(?<![:\d])(\d{1,2}):(\d{2})(?!:\d)")
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        hour, minute = int(m.group(1)), int(m.group(2))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            continue
        fixed = "%02d.%02d" % (hour, minute)
        findings.append(_finding(
            "TFC-07", "Colon between hour and minute: %r -> %r"
            % (m.group(0), fixed),
            "warning", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_ordinal(text, findings, taken):
    for m in re.finditer(r"\b(\d+)(st|nd|rd|th)\b", text):
        fixed = "%s." % m.group(1)
        findings.append(_finding(
            "TFC-12", "English ordinal: %r -> %r" % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_month(text, findings, taken):
    names = "|".join(sorted(
        list(EN_MONTHS) + list(EN_WEEKDAYS), key=len, reverse=True))
    pat = re.compile(r"\b(%s)\b" % names, re.IGNORECASE)
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        key = m.group(1).lower()
        turkish = EN_MONTHS.get(key, (EN_WEEKDAYS.get(key), None))[0]
        # Months/weekdays are lowercase in Turkish unless part of a
        # specific date, so case is applied to the lowercase form.
        fixed = _preserve_case(m.group(1), turkish.lower())
        findings.append(_finding(
            "TFC-11", "English month/weekday name: %r -> %r"
            % (m.group(1), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _looks_like_time(text, match):
    """True when a "H.MM" match is really a Turkish time, not a decimal.

    Turkish writes times with a dot (14.30), so "14.30" is ambiguous:
    it is a time when the word "saat" precedes it, or when a time
    suffix ('da/'de/'ta/'te/...) or a time range (14.30-15.30) follows.
    A bare "14.30" with no such marker is read as a decimal — write
    "saat 14.30" to mark it as a time.
    """
    token = match.group(0)
    m = re.fullmatch(r"(\d{1,2})\.(\d{2})", token)
    if not m:
        return False
    hour, minute = int(m.group(1)), int(m.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return False
    before = text[max(0, match.start() - 12):match.start()]
    if re.search(r"\bsaat\s*$", before, re.IGNORECASE):
        return True
    after = text[match.end():match.end() + 6]
    if re.match(r"'(da|de|ta|te|dan|den|tan|ten|ye|ya|a|e)\b", after):
        return True
    return bool(re.match(r"[-–—]\d{1,2}\.\d{2}", after))


def _rule_decimal(text, findings, taken):
    # English decimal: 29.99 / 3.14 / 1,234.56. Deliberately NOT matched:
    # Turkish dates (11.12.2026), Turkish numbers (1.234,56) and Turkish
    # thousands (1.234) — the lookarounds and the 1-2 digit fractional
    # part keep those out. Turkish times (saat 14.30, 14.30'da) are
    # skipped by _looks_like_time.
    pat = re.compile(
        r"(?<!\d\.)(?:\d{1,3}(?:,\d{3})+\.\d+|\d+\.\d{1,2})(?!\.\d)(?!,?\d)")
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        if _looks_like_time(text, m):
            continue
        fixed = _en_number_to_tr(m.group(0))
        findings.append(_finding(
            "TFC-01", "English decimal point: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_thousands(text, findings, taken):
    pat = re.compile(r"\b\d{1,3}(?:,\d{3})+(?!\.\d)(?!,?\d)")
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        fixed = m.group(0).replace(",", ".")
        findings.append(_finding(
            "TFC-02", "English thousands comma: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_percent(text, findings, taken):
    # 50% / 50 % -> %50; % 50 -> %50; 50‰ -> ‰50 (TDK: the sign
    # precedes the number, no space).
    pat_after = re.compile(r"(\d+(?:[.,]\d+)?)\s*([%‰])")
    for m in pat_after.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        fixed = "%s%s" % (m.group(2), m.group(1))
        findings.append(_finding(
            "TFC-06", "Percent/per-mille after the number: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))
    pat_space = re.compile(r"([%‰])\s+(\d+(?:[.,]\d+)?)")
    for m in pat_space.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        fixed = "%s%s" % (m.group(1), m.group(2))
        findings.append(_finding(
            "TFC-06", "Space after the percent sign: %r -> %r"
            % (m.group(0), fixed),
            "error", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_ascii(text, findings, taken):
    pat = re.compile(r"\b(%s)\b" % "|".join(ASCII_SUBSTITUTES),
                     re.IGNORECASE)
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        original = m.group(1)
        # Python's lower() maps "İ" to "i" + combining dot (U+0307);
        # strip it so "İstanbul" looks up as "istanbul".
        key = original.lower().replace("̇", "")
        canonical, proper = ASCII_SUBSTITUTES[key]
        if proper:
            fixed = canonical if not original.isupper() \
                else _tr_upper(canonical)
        else:
            fixed = _preserve_case(original, canonical)
        if fixed == original:
            continue  # already correct Turkish (e.g. "İyi", "ipek")
        findings.append(_finding(
            "TFC-10", "ASCII substitute for İ/ı: %r -> %r"
            % (original, fixed),
            "warning", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_quotes(text, findings, taken):
    for m in re.finditer(r'"([^"\n]{1,200})"', text):
        fixed = "“%s”" % m.group(1)
        findings.append(_finding(
            "TFC-13", "Straight double quotes in Turkish prose: "
            "%r -> %r" % (m.group(0), fixed),
            "warning", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


def _rule_ungrouped(text, findings, taken):
    # 1500000 lira / 1250 TL -> 1.500.000 lira / 1.250 TL (TDK groups
    # four-or-more-digit numbers in threes). Only in money/count
    # contexts, and never a year or part of a dotted number.
    words = "|".join(re.escape(w) for w in COUNT_WORDS)
    pat = re.compile(r"(?<!\d\.)\b(\d{4,7})\s+(%s)\b" % words)
    for m in pat.finditer(text):
        if any(s <= m.start() < e for s, e in taken):
            continue
        fixed = "%s %s" % (_group_thousands(m.group(1)), m.group(2))
        findings.append(_finding(
            "TFC-15", "Ungrouped thousands: %r -> %r"
            % (m.group(0), fixed),
            "warning", m.start(), m.end(), fixed))
        taken.append((m.start(), m.end()))


# Composite rules first (they claim the largest spans), then the
# single-token rules. check() dedups by span, so a piece of text is
# reported once, under the most specific rule.
_RULES = (
    _rule_currency, _rule_us_date, _rule_day_month, _rule_phone,
    _rule_postal, _rule_unit, _rule_time12, _rule_colon_time,
    _rule_ordinal, _rule_month, _rule_decimal, _rule_thousands,
    _rule_percent, _rule_ascii, _rule_quotes, _rule_ungrouped,
)


def check(text):
    """Return the list of findings for *text*, sorted by position."""
    findings, taken = [], []
    for rule in _RULES:
        rule(text, findings, taken)
    findings.sort(key=lambda f: (f["start"], f["end"]))
    return findings


def fix(text):
    """Apply all fixes, re-check, and repeat until clean.

    Re-checking between passes is what makes composite fixes safe:
    a currency fix also repairs the decimal inside it, a date fix
    also repairs the month name inside it, and a postal fix does not
    stop the İ inside the city name from being fixed on the next
    pass. Stops after 6 passes or when the text stops changing.
    """
    current = text
    for _ in range(6):
        findings = check(current)
        if not findings:
            break
        fixed = current
        for f in sorted(findings, key=lambda x: x["start"], reverse=True):
            if f["fix"] is None:
                continue
            fixed = fixed[:f["start"]] + f["fix"] + fixed[f["end"]:]
        if fixed == current:
            break
        current = fixed
    return current


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _read_input(path):
    if path is None or path == "-":
        return sys.stdin.read()
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _cmd_check(args):
    text = _read_input(args.file)
    findings = check(text)
    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = len(findings) - errors
    if args.json:
        print(json.dumps({"findings": findings, "errors": errors,
                          "warnings": warnings},
                         ensure_ascii=False, indent=2))
    else:
        if not findings:
            print("OK: no formatting issues found.")
        for f in findings:
            print("%s [%s] (%d-%d): %s"
                  % (f["code"], f["severity"], f["start"], f["end"],
                     f["message"]))
        print("%d error(s), %d warning(s)." % (errors, warnings))
    if errors:
        return 1
    if args.strict and warnings:
        return 1
    return 0


def _cmd_fix(args):
    text = _read_input(args.file)
    print(fix(text), end="" if text.endswith("\n") else "\n")
    return 0


def _cmd_format_number(args):
    try:
        print(format_number(args.value))
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


def _cmd_format_money(args):
    try:
        print(format_money(args.value, args.currency))
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


def _cmd_format_date(args):
    try:
        print(format_date(args.value, long=args.long))
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


def _cmd_format_phone(args):
    try:
        print(format_phone(args.value))
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="turkish_format_check",
        description="Catch English-style formatting inside Turkish text.")
    parser.add_argument("--version", action="version",
                        version="turkish-format-check %s" % VERSION)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="check text for formatting issues")
    p.add_argument("file", nargs="?", default="-",
                   help="file to check, or - / omit for stdin")
    p.add_argument("--json", action="store_true",
                   help="machine-readable output")
    p.add_argument("--strict", action="store_true",
                   help="warnings also fail the build (exit 1)")
    p.set_defaults(func=_cmd_check)

    p = sub.add_parser("fix", help="print the fixed text")
    p.add_argument("file", nargs="?", default="-",
                   help="file to fix, or - / omit for stdin")
    p.set_defaults(func=_cmd_fix)

    p = sub.add_parser("format-number", help="1234.56 -> 1.234,56")
    p.add_argument("value")
    p.set_defaults(func=_cmd_format_number)

    p = sub.add_parser("format-money", help="29.99 TRY -> 29,99 ₺")
    p.add_argument("value")
    p.add_argument("currency", nargs="?", default="TRY")
    p.set_defaults(func=_cmd_format_money)

    p = sub.add_parser("format-date", help="2026-12-11 -> 11.12.2026")
    p.add_argument("value")
    p.add_argument("--long", action="store_true",
                   help='long form: "11 Aralık 2026"')
    p.set_defaults(func=_cmd_format_date)

    p = sub.add_parser("format-phone", help="+905321234567 -> +90 532 123 45 67")
    p.add_argument("value")
    p.set_defaults(func=_cmd_format_phone)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    except UnicodeDecodeError as exc:
        print("error: cannot read file as UTF-8: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
