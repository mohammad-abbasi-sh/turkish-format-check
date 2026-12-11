# Examples — before / after

Each example shows the checker's output and the fixed text. All of
them are covered by tests in `tests/test_turkish_format_check.py`.

## 1. A product description with eight errors

Before:

```text
Fiyat ₺29.99. Toplantı December 11, 2026 saat 2:30 PM, Istanbul'da. November ayında 10km yol, 50% indirim. Ara: (532) 123-4567.
```

```text
$ python3 scripts/turkish_format_check.py check sample-tr.txt
TFC-03 [error] (6-12): Currency symbol before the amount: '₺29.99' -> '29,99 ₺'
TFC-04 [error] (23-40): US/English date: 'December 11, 2026' -> '11.12.2026'
TFC-05 [error] (46-53): 12-hour time: '2:30 PM' -> '14.30'
TFC-10 [warning] (55-63): ASCII substitute for İ/ı: 'Istanbul' -> 'İstanbul'
TFC-11 [error] (68-76): English month/weekday name: 'November' -> 'Kasım'
TFC-14 [error] (84-88): Missing space before unit: '10km' -> '10 km'
TFC-06 [error] (94-97): Percent/per-mille after the number: '50%' -> '%50'
TFC-08 [error] (112-126): US-style phone number: '(532) 123-4567' -> '+90 532 123 45 67'
7 error(s), 1 warning(s).
```

After (`fix`, then `check` exits 0):

```text
Fiyat 29,99 ₺. Toplantı 11.12.2026 saat 14.30, İstanbul'da. Kasım ayında 10 km yol, %50 indirim. Ara: +90 532 123 45 67.
```

## 2. An invoice line

Before: `Fatura: TL 29.99, 12/11/2026, 1500000 lira.`

After: `Fatura: 29,99 ₺, 11.12.2026, 1.500.000 lira.`

Three rules in one line — TFC-03 (currency + decimal), TFC-04
(US date, read month-first), TFC-15 (ungrouped thousands,
warning) — and the fix applies all three without touching the
rest.

## 3. An address block

Before:

```text
Örnek Ltd.
İstanbul, 34000, Türkiye
```

After:

```text
Örnek Ltd.
34000 İstanbul, Türkiye
```

TFC-09 puts the postal code before the city (PTT format). The
same rule leaves `İstanbul, 34000 kişi geldi` alone — that is a
count, not an address.

## 4. A date and time in running text

Before: `1st toplantı 11 December 2026 saat 2:30 PM.`

After: `1. toplantı 11 Aralık 2026 saat 14.30.`

TFC-12 (ordinal), TFC-04 (long date — note the Turkish long date
takes NO dot after the day: `11 Aralık 2026`, not `11. Aralık
2026`), TFC-05 (12-hour time, keeping the sentence period).

## 5. A quote and a temperature

Before: `Dedi ki "Sıcaklık 20°C".`

After: `Dedi ki “Sıcaklık 20 °C”.`

TFC-13 (straight quotes, warning) and TFC-14 (space before the
unit).

## 6. What is NOT flagged

```text
Fiyat 29,99 ₺. Toplantı 11.12.2026 saat 14.30, İstanbul'da. Kasım ayında 10 km yol, %50 indirim. Ara: +90 532 123 45 67.
```

`check` on this text exits 0 with `OK: no formatting issues
found.` Turkish dates, Turkish numbers, a correctly written
percent, a correctly written phone number and a correctly written
İ are all left alone.

## 7. Formatters

```bash
$ python3 scripts/turkish_format_check.py format-number 1234.56
1.234,56
$ python3 scripts/turkish_format_check.py format-money 29.99 TRY
29,99 ₺
$ python3 scripts/turkish_format_check.py format-date 2026-12-11
11.12.2026
$ python3 scripts/turkish_format_check.py format-date 2026-12-11 --long
11 Aralık 2026
$ python3 scripts/turkish_format_check.py format-phone +905321234567
+90 532 123 45 67
```
