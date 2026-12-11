# Formatting rules — why each TFC rule exists

Every rule below states the Turkish convention (all of them cite
TDK — Türk Dil Kurumu, `tdk.gov.tr`), the English habit that
replaces it, and the edge the checker deliberately leaves alone.
The checker is deterministic: it finds patterns, not intent. When
a pattern is ambiguous, the rule says which side it falls on and
why.

Sources: TDK "Sayıların Yazılışı" (numbers, percent, decimals,
thousands, ordinals) and TDK "Nokta" / "Noktalama ve Diğer
İşaretler" (dots in dates and times, unit spacing).

## TFC-01 English decimal point (error)

Turkish uses a comma as the decimal separator and a dot for
thousands: `29,99`, `1.234,56`. English does the opposite:
`29.99`, `1,234.56`. A Turkish reader parses `29.99` as two
numbers or as a typo; a price of `29.99` in a Turkish invoice is
wrong, not informal. TDK: "Sayılarda kesirler virgülle ayrılır:
15,2; 5,26."

Edge cases the checker handles: `1.234,56` (already Turkish) is
never flagged; `11.12.2026` (a Turkish date) is never flagged; a
bare `1.234` (Turkish thousands, three digits after the dot) is
never flagged — an English decimal with three fractional digits
is rare, a Turkish thousands group is common, so the ambiguity is
resolved in favour of Turkish. `2.0.1` (a version number) is never
flagged. A Turkish time (`saat 14.30`, `14.30'da`) is never
flagged either — see the time/decimal note at the end.

## TFC-02 English thousands comma (error)

`1,234` in Turkish is either a decimal comma followed by a
three-digit fraction (`1,234` = 1.234) or an English thousands
separator. In running Turkish text it is the latter often enough
that the checker flags it and fixes it to `1.234`. `1,234.56`
belongs to TFC-01 (the decimal point claims the whole number) and
is reported once, not twice. A bare `1,234` with no following
thousands group is left alone — on its own it reads as a Turkish
decimal.

## TFC-03 currency before the amount (error)

TDK puts the currency symbol after the amount with a space:
`100 ₺`, `1.500 TL`. English puts it before: `₺100`, `$100`,
`TL 100`. The fix moves the symbol and repairs the decimal inside
the amount in the same step, so `₺29.99` becomes `29,99 ₺` in one
finding — TFC-01 does not also fire on the same span. `100 TL`
(symbol already after the amount) is never flagged: it is correct
Turkish. `TL 100` is normalised to `100 ₺` — the symbol is the
preferred form, the same way the German twin normalises `EUR` to
`€`.

## TFC-04 US/English date (error)

`12/11/2026`, `2026/12/11`, `December 11, 2026`, `Dec 11, 2026`
all become `11.12.2026`. The slash order is the danger: `12/11`
read as US month/day is December 11, read as Turkish day/month
is November 12 — one of the two readings is always wrong. The
checker reads slash dates as US month-first and says so in every
report; write Turkish dates with dots (`11.12.2026`) to avoid the
ambiguity entirely. A long date with an English month name
(`11 December 2026`) becomes `11 Aralık 2026` — with NO dot after
the day number, because TDK writes long dates without one
(`29 Ekim 1923`). The month-name form is claimed whole by TFC-04,
so `December 11, 2026` is one TFC-04 finding, not TFC-04 plus
TFC-11.

Not flagged: ISO `2026-12-11` (the correct machine format, fine
in code and in prose that quotes code) and Turkish `11.12.2026`
and `11 Aralık 2026`.

## TFC-05 12-hour time (error)

Turkish uses the 24-hour clock with a dot: `14.30`. `2:30 PM`,
`2:30pm`, `9:15 AM` become `14.30`, `09.15`. 12 AM is `00.00`,
12 PM is `12.30` — the noon/midnight edge is the one humans get
wrong, so the checker converts it explicitly. The fix never eats
the sentence period: `2:30 PM.` becomes `14.30.`, not `14.30` —
the trailing dot after `M` is consumed only as part of `P.M.`.

## TFC-06 percent after the number (error)

TDK: "Yüzde ve binde işaretleri yazılırken sayılarla işaret
arasında boşluk bırakılmaz: %25, ‰50" — and the sign precedes the
number: `%50`, not `50%`. English puts it after: `50%`. `50 %`
and `% 50` are both fixed to `%50`; `50‰` becomes `‰50` by the
same rule. This is the sharpest Turkish/German difference in the
whole skill: German wants `19 %` (space, after), Turkish wants
`%50` (no space, before). A text that gets this wrong is
instantly recognisable as translated English.

## TFC-07 time with a colon (warning, TDK)

TDK: "Saat ve dakika arasına iki nokta (14:30) konulması yazım
yanlışıdır; doğrusu tek noktadır (14.30)." A colon between hour
and minute is a spelling error in written Turkish; the dot is
correct. This is a warning, not an error, because screens,
timetables and digital clocks show colons everywhere, and a text
that quotes a screen (`14:30` on the display) is not wrong to
quote it. `12:30:45` (with seconds) is never flagged — the rule
only matches a bare `HH:MM`.

## TFC-08 US-style phone (error)

`(532) 123-4567` and `+90-532-123-45-67` become
`+90 532 123 45 67`. Turkish numbers group with spaces; hyphens
between the blocks and parentheses around the area code are the
US habit. `+90 532 123 45 67` and `0532 123 45 67` are never
flagged. The fix regroups the subscriber part 3-2-2
(`123 45 67`), which is the Turkish convention; the dashed form
(`+90-532-...`) only has its dashes replaced with spaces.

## TFC-09 postal code after the city (warning)

`İstanbul, 34000` becomes `34000 İstanbul`: the Turkish address
order puts the postal code before the city (PTT format). The city
pattern matches a single capitalised word from a list of major
Turkish cities; a two-word city is not caught — that is a
documented gap, not a false positive to chase. This is a warning
because the code-after-city form also appears in contexts that
are not addresses (`İstanbul, 34000 kişi geldi` is a count, not
an address, and is never flagged — the rule only fires when the
code is followed by punctuation or the end of the line).

## TFC-10 ASCII substitutes for İ/ı (warning)

`Istanbul` → `İstanbul`, `Izmir` → `İzmir`, `Isik` → `Işık`,
`Iyi` → `İyi`, `Inonu` → `İnönü`, `Ibrahim` → `İbrahim`. The
mapping is word-boundary and case-aware (`Istanbul` →
`İstanbul`, `ISTANBUL` → `İSTANBUL`, `istanbul` → `İstanbul`,
`isik` → `ışık`, `Isik` → `Işık`). This is a warning, not an
error, because ASCII contexts exist: URLs, e-mail addresses,
usernames and source code legitimately use `Istanbul`. The
checker cannot tell prose from a URL, so it warns and lets the
human decide. Only the twelve listed words are mapped — `s`→`ş`
and `g`→`ğ` rewriting is deliberately NOT attempted, because
over-eager ASCII folding produces false positives. And the
dotless-I words are left alone: `Isparta` and `Irmak` are correct
Turkish (capital ı is `I`), as are lowercase `iyi` and `ipek`.

## TFC-11 English month/weekday names (error)

`January` → `Ocak`, `February` → `Şubat`, `March` → `Mart`,
`May` → `Mayıs`, `November` → `Kasım`, `December` → `Aralık`,
`Monday` → `Pazartesi`, `Friday` → `Cuma`. All twelve English
months differ from Turkish (unlike German, where five are
spelled the same), so all twelve are flagged. Months and weekdays
are lowercase in Turkish unless part of a specific date, so the
fix is case-aware: `november` → `kasım`, `November` → `Kasım`,
`NOVEMBER` → `KASIM`. A month name inside a US date
(`December 11, 2026`) is claimed by TFC-04; a month name after a
bare day number (`11 December 2026`) is claimed by TFC-04 as a
long date. `Mar` is never flagged — it is the Turkish
abbreviation of Mart too.

## TFC-12 English ordinals (error)

`1st`, `2nd`, `3rd`, `4th` become `1.`, `2.`, `3.`, `4.` — the
Turkish ordinal is the number followed by a dot (TDK: `15.`,
`56.`; or with an apostrophe and suffix: `5'inci`, `6'ncı`).
`1.` in correct Turkish text is never flagged.

## TFC-13 straight double quotes (warning)

`"Merhaba"` becomes `“Merhaba”` — Turkish quotation marks are
the curly pair. The fix only converts *paired* quotes: a lone `"`
(an inch mark, a truncated quote) is left alone, because pairing
it would be a guess. This is a warning because straight quotes
are also correct in code, in JSON and in some corporate styles —
in prose they are wrong, in code they are not, and the checker
does not know which it is looking at.

## TFC-14 missing space before unit (error)

`20°C` → `20 °C`, `10km` → `10 km`, `5kg` → `5 kg`, `3m` → `3 m`.
TDK: "Sayı ve ölçü birimi kısaltmaları aralarında boşluk
bırakılır... 15 °C gibi." Covered units: °C, km, kg, g, mg, m,
cm, mm, l, ml. The pattern requires the unit directly after the
digits, so `10 km` is never flagged, and `15min` is never flagged
(the `m` is followed by `in`, not a word boundary). `5G` (the
mobile network) is never flagged — the unit `g` is lowercase.

## TFC-15 ungrouped thousands (warning)

`1500000 lira` → `1.500.000 lira`, `1250 TL` → `1.250 TL`.
TDK: four-or-more-digit numbers are grouped in threes with dots
(`326.197`, `49.750.812`, `1.500 TL`, `1.250.000 kişi`). The rule
only fires in money/count contexts (TL, ₺, lira, kişi, adet,
kilogram, km, metre, sayfa) — a bare `1000` or a year (`2026
yılında`) is never flagged, because without context the number
could be a code or a year.

## The time/decimal ambiguity — how it is resolved

Turkish writes times with a dot (`14.30`), so a bare `14.30` is
both a valid time and an English-style decimal. The checker
resolves it by context: `14.30` is treated as a time (never
flagged by TFC-01) when the word `saat` precedes it, or when a
time suffix follows (`14.30'da`, `14.30'dan`), or when it is part
of a range (`14.30-15.30`). Without any of those markers it is
read as a decimal — `Fiyat 14.30 lira` is a price, not a time.
Write `saat 14.30` to mark a time unambiguously.

## How overlaps are resolved

Rules run composite-first (currency, US date, day+month, phone,
postal, unit, 12-hour time, colon time, ordinal, month, decimal,
thousands, percent, ASCII, quotes, ungrouped), and a finding never
overlaps a span an earlier rule already claimed. `fix()` then
applies the fixes and re-checks, up to 6 passes, so a fix that
exposes a new finding (a currency fix that reveals a decimal, a
postal fix that reveals an ASCII substitute in the city name) is
caught on the next pass. The test suite asserts the round-trip:
`fix()` output re-checks to zero findings on every test vector.
