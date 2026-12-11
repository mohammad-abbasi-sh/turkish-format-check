---
name: turkish-format-check
description: Catch English-style formatting inside Turkish text — English decimals (29.99 instead of 29,99), US dates (12/11/2026 instead of 11.12.2026), 12-hour times (2:30 PM instead of 14.30), currency before the amount (₺100 instead of 100 ₺), percent after the number (50% instead of %50), colon times (14:30 instead of 14.30), ASCII substitutes for İ/ı (Istanbul instead of İstanbul), English month names (November instead of Kasım), straight quotes, missing spaces before units (20°C), and 5 more rules (TFC-01..TFC-15), each with an automatic fix, plus Turkish formatters for numbers, money, dates and phones. Use when an agent writes, translates, edits or reviews Turkish text — a blog post, an email, a product description, a form, an invoice draft, UI strings — or before publishing anything in Turkish. Also use before sending Turkish text to a client or a printer: a wrong decimal separator changes a price.
---

# Turkish format check — stop shipping Turkish text formatted like English

Agents write Turkish the way they write English, because English is
most of their training data. The mistakes are specific and
repeatable: a price written as `₺29.99` (Turkish is `29,99 ₺` —
comma decimal, symbol after the amount), a date as `December 11,
2026` (Turkish is `11.12.2026`), a time as `2:30 PM` (Turkish is
`14.30` — dot, not colon, and no AM/PM), a percent as `50%`
(Turkish is `%50` — the sign comes first), a city as `Istanbul`,
a month as `November`, a temperature as `20°C` (TDK wants `20 °C`).
Each one on its own looks like a typo; together they mark the text
as machine-written English in a Turkish coat — and one of them, the
decimal separator, changes the meaning of a price.

This skill is the deterministic check for all of it: one
zero-dependency stdlib tool, 15 rules (TFC-01..TFC-15), an automatic
fix for every rule, and formatters for numbers, money, dates and
phones. It is the Turkish twin of `german-format-check` — same job,
different language, and the rules really do differ (`%50` vs
`19 %`, `14.30` vs `14:30 Uhr`, `11 Aralık 2026` with no dot after
the day). It complements the tools that already exist:
`locale-trap-hunter` audits source code for locale traps (Turkish-I
in code, `parseFloat`, slugs) — it never looks at prose;
`turkish-data-validation` validates structured fields (TCKN, VKN,
IBAN, phone, plate, postal code) and formats single values — it
never audits running text. This repo is the prose-audit layer both
of them are missing.

## The contract

1. **Check first, with the tool — never eyeball it.** Run the
   bundled checker (zero-dependency, Python stdlib only):

   ```bash
   python3 scripts/turkish_format_check.py check text-tr.txt
   python3 scripts/turkish_format_check.py check --json - < text-tr.txt
   echo "Fiyat 29.99 lira." | python3 scripts/turkish_format_check.py check -
   ```

   Exit codes: `0` = clean · `1` = errors found (or warnings, with
   `--strict`) · `2` = usage error. `--json` gives machine-readable
   output for CI. Each finding names its rule code, its position
   and its suggested fix.

2. **Fix with the tool, then re-check.** Never hand-edit a fix the
   tool can make — hand edits introduce new errors (a fixed
   decimal inside a currency amount, a month name inside a date):

   ```bash
   python3 scripts/turkish_format_check.py fix text-tr.txt > text-tr.fixed.txt
   python3 scripts/turkish_format_check.py check text-tr.fixed.txt
   ```

   `fix` applies the fixes and re-checks internally until the text
   is clean, so composite cases (a currency amount that also has
   an English decimal, a date that also has an English month) come
   out right. Do not report a text as fixed after editing it —
   re-run `check` until it exits 0 and quote the final `OK` line.

3. **Format new values with the formatters, never by hand.**

   ```bash
   python3 scripts/turkish_format_check.py format-number 1234.56   # 1.234,56
   python3 scripts/turkish_format_check.py format-money 29.99 TRY  # 29,99 ₺
   python3 scripts/turkish_format_check.py format-date 2026-12-11   # 11.12.2026
   python3 scripts/turkish_format_check.py format-date 2026-12-11 --long  # 11 Aralık 2026
   python3 scripts/turkish_format_check.py format-phone +905321234567  # +90 532 123 45 67
   ```

   A hand-formatted number is how `1,234.56` slips into a Turkish
   invoice. Use the formatter and the number is right by
   construction.

## The 15 rules

| Code | Rule | Wrong | Right |
|------|------|-------|-------|
| TFC-01 | English decimal point | 29.99 · 3.14 · 1,234.56 | 29,99 · 3,14 · 1.234,56 |
| TFC-02 | English thousands comma | 1,234 · 1,000,000 | 1.234 · 1.000.000 |
| TFC-03 | Currency before amount | ₺29.99 · TL 100 · $100 | 29,99 ₺ · 100 ₺ · 100 $ |
| TFC-04 | US/English date | 12/11/2026 · December 11, 2026 · 11 December 2026 | 11.12.2026 · 11 Aralık 2026 |
| TFC-05 | 12-hour time | 2:30 PM · 9:15 AM | 14.30 · 09.15 |
| TFC-06 | Percent after the number | 50% · % 50 | %50 |
| TFC-07 | Time with a colon (TDK) | 14:30 | 14.30 |
| TFC-08 | US-style phone | (532) 123-4567 · +90-532-123-45-67 | +90 532 123 45 67 |
| TFC-09 | Postal code after the city | İstanbul, 34000 | 34000 İstanbul |
| TFC-10 | ASCII İ/ı substitutes | Istanbul · Izmir · Isik · Iyi | İstanbul · İzmir · Işık · İyi |
| TFC-11 | English month/weekday names | November · December · Monday | Kasım · Aralık · Pazartesi |
| TFC-12 | English ordinals | 1st · 2nd · 3rd | 1. · 2. · 3. |
| TFC-13 | Straight double quotes | "Merhaba" | “Merhaba” |
| TFC-14 | Missing space before unit | 20°C · 10km · 5kg | 20 °C · 10 km · 5 kg |
| TFC-15 | Ungrouped thousands | 1500000 lira · 1250 TL | 1.500.000 lira · 1.250 TL |

Severity: TFC-07, TFC-09, TFC-10, TFC-13 and TFC-15 are
**warnings** — they do not fail the build unless `--strict` is
passed. The other ten are **errors**. See
`references/formatting-rules.md` for the reasoning behind each rule
(all rules cite TDK — Türk Dil Kurumu) and
`references/examples.md` for worked before/after cases.

## Workflow

```text
write Turkish text -> check -> fix -> check again (exit 0) -> publish
```

Put `check` in CI for any repository that ships Turkish copy: a
failing build on TFC-01..TFC-06, TFC-08, TFC-11, TFC-12 and TFC-14
catches the errors that change meaning or look unprofessional,
while the warnings (TFC-07, TFC-09, TFC-10, TFC-13, TFC-15) stay
advisory unless `--strict` is set.

## MCP server

`mcp-server/turkish_format_check_mcp_server.py` exposes the same
capability over stdio JSON-RPC: `check_text`, `fix_text`,
`format_number`, `format_money`, `format_date` and
`list_turkish_format_checks`. See `tests/test_mcp_server.py` for a
full lifecycle test.

## Limits — say them in every report

- **ISO dates in code are fine.** `2026-12-11` is never flagged:
  it is the correct machine format, and Turkish prose that quotes
  it (a filename, an API field, a log line) should keep it.
- **ASCII substitutes are warnings, not errors.** `Istanbul` in a
  URL, an e-mail address, a username or source code is correct —
  those contexts cannot carry İ. Only fix them in prose. The
  checker cannot tell prose from a URL, so it warns and lets the
  human decide.
- **The quotes fix needs paired quotes.** A lone `"` (an inch
  mark, a truncated quote) is left alone — pairing it would guess.
- **A bare `14.30` with no marker reads as a decimal.** Turkish
  writes times with a dot, so `14.30` is both a time and an
  English-style decimal. The checker treats it as a time only when
  the word `saat` precedes it or a time suffix (`14.30'da`) or a
  range (`14.30-15.30`) follows — otherwise it flags it as a
  decimal. Write `saat 14.30` to mark a time unambiguously.
- **Slash dates are read as US month-first.** `12/11/2026` becomes
  `11.12.2026` (December 11). If the writer meant day-first,
  the fix swaps day and month — write Turkish dates with dots
  (`11.12.2026`) to avoid the ambiguity entirely.
- **The phone formatter assumes 10-digit national numbers**
  (3-digit area code + 7-digit subscriber, grouped 3-2-2). That
  covers every Turkish mobile and landline; it does not handle
  short numbers or extensions.
- **The checker is Turkish-only (tr-TR).** Azerbaijani and other
  Turkic languages share the percent-before rule but differ in
  details — roadmap, not v1.
