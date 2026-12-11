# turkish-format-check

**Catch English-style formatting inside Turkish text — the deterministic checker agents were missing.**

Agents write Turkish the way they write English, because English is
most of their training data. The mistakes are specific and
repeatable: a price as `₺29.99` (Turkish is `29,99 ₺` — comma
decimal, symbol after the amount), a date as `December 11, 2026`
(Turkish is `11.12.2026`), a time as `2:30 PM` (Turkish is `14.30`
— dot, not colon, and no AM/PM), a percent as `50%` (Turkish is
`%50` — the sign comes first), a city as `Istanbul`, a month as
`November`, a temperature as `20°C` (TDK wants `20 °C`). Each one
on its own looks like a typo; together they mark the text as
machine-written English in a Turkish coat — and one of them, the
decimal separator, changes the meaning of a price.

## What it checks

| Code | Rule | Wrong | Right |
|------|------|-------|-------|
| TFC-01 | English decimal point | 29.99 · 1,234.56 | 29,99 · 1.234,56 |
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
passed. The other ten are **errors**.

Formatters: numbers (`1234.56` → `1.234,56`), money (`29.99 TRY`
→ `29,99 ₺`), dates (`2026-12-11` → `11.12.2026` / `11 Aralık
2026`), phones (`+905321234567` → `+90 532 123 45 67`).

## Before / after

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

$ python3 scripts/turkish_format_check.py fix sample-tr.txt
Fiyat 29,99 ₺. Toplantı 11.12.2026 saat 14.30, İstanbul'da. Kasım ayında 10 km yol, %50 indirim. Ara: +90 532 123 45 67.
```

## Honest framing: what already exists

Turkish locale help exists — as a code scanner, a field
validator, or a general locale pack:

- [iliryaarikan77-cyber/locale-trap-hunter](https://github.com/iliryaarikan77-cyber/locale-trap-hunter)
  — a Claude skill that audits *source code* for locale traps
  (Turkish-I in `toUpperCase`, `parseFloat("1.249,90")`,
  `String.format`, slugs, search collation). It never looks at
  prose: it cannot find `50%` in an article or `2:30 PM` in an
  email.
- [turkish-data-validation](https://github.com/mohammad-abbasi-sh/turkish-data-validation)
  — validates structured *fields* (TCKN, VKN, IBAN, phone, plate,
  postal code) and formats single values. It never audits running
  text.
- [Lord1Egypt/awesome-skill-forge](https://github.com/Lord1Egypt/awesome-skill-forge)
  (`turkish-locale`) — a Hermes locale pack: Turkish news,
  BIST100 tracking, daily briefs, personality template. No
  formatting audit at all.
- [german-format-check](https://github.com/mohammad-abbasi-sh/german-format-check)
  — the proven German twin of this skill: same job, different
  language, and the rules really do differ (`%50` vs `19 %`,
  `14.30` vs `14:30 Uhr`, `11 Aralık 2026` with no dot).

A GitHub repository search on 2026-12-11 for "turkish format
checker", "turkish formatting skill" and "turkish-format-check"
returned 0 dedicated repositories for prose formatting (the only
hits were the code scanner above and our own field validator).
None of the neighbours is an agent skill with a deterministic
stdlib checker, an automatic fix, a Cursor rule and an MCP server
for Turkish *prose*. This repo is that layer — it complements the
code scanner and the field validator, it does not replace them.

## Install

**Claude Code / Claude.ai** — copy the skill directory, or upload
the `dist/turkish-format-check-skill.zip`:

```bash
cp -r skills/turkish-format-check ~/.claude/skills/
```

**Cursor** — copy `cursor/turkish-format-check.mdc` into your
project's `.cursor/rules/` (see `cursor/README.md` for Windsurf,
Cline and Continue).

**MCP (any client)** — the stdio server in `mcp-server/` exposes
`check_text`, `fix_text`, `format_number`, `format_money`,
`format_date` and `list_turkish_format_checks`:

```json
{
  "mcpServers": {
    "turkish-format-check": {
      "command": "python3",
      "args": ["mcp-server/turkish_format_check_mcp_server.py"]
    }
  }
}
```

**Direct use** — no install, no dependencies (Python 3.9+ stdlib
only):

```bash
python3 skills/turkish-format-check/scripts/turkish_format_check.py check text-tr.txt
python3 skills/turkish-format-check/scripts/turkish_format_check.py fix text-tr.txt
python3 skills/turkish-format-check/scripts/turkish_format_check.py format-money 29.99 TRY
```

Exit codes: `0` = clean · `1` = errors found (or warnings, with
`--strict`) · `2` = usage error. `--json` gives machine-readable
output for CI.

## Verification (no statistical claims without a run)

- **199 tests pass** (`pytest tests/` — 189 engine/CLI tests, 10
  MCP stdio tests): every rule code with positive and negative
  vectors, `fix()` round-trips to zero findings on every test
  vector and on both fixtures, the four formatters including edge
  cases (negative numbers, zero, large numbers, `29.99 TRY`,
  long-form `11 Aralık 2026`), CLI exit codes and `--json`
  output, and MCP stdio end-to-end (initialize → tools/list →
  tools/call).
- The demo paragraph (`tests/fixtures/sample-tr.txt`) is checked
  at 7 errors + 1 warning and fixes to a text that re-checks
  clean; the clean fixture (`tests/fixtures/sample-clean-tr.txt`)
  exits 0.
- Four bugs were caught by the tests before release, not after:
  the decimal rule flagged Turkish times (`saat 14.30` read as
  `14,30` — fixed with a time-context check); the 12-hour-time
  fix ate the sentence period (`2:30 PM.` → `14.30` without the
  dot — the trailing dot is now consumed only as part of `P.M.`);
  Python's `lower()` maps `İ` to `i` + combining dot, which broke
  the ASCII-substitute lookup with a `KeyError`; and lowercase
  English months fixed to capitalised Turkish (`may` → `Mayıs`
  instead of `mayıs`).

## What it does not do

- It does not detect the language of a text. A whole English
  paragraph inside a Turkish document is a language-detection
  problem, not a formatting one.
- It does not flag ISO dates (`2026-12-11`) — the correct machine
  format, fine in code and in prose that quotes code.
- ASCII substitutes (TFC-10) are warnings because URLs, e-mail
  addresses and code legitimately use them; the checker cannot
  tell prose from a URL.
- A bare `14.30` with no marker reads as a decimal. Write `saat
  14.30` (or `14.30'da`) to mark a time unambiguously.
- Slash dates are read as US month-first (`12/11/2026` →
  `11.12.2026`). Write Turkish dates with dots to avoid the
  ambiguity.
- The phone formatter assumes 10-digit national numbers
  (3-digit area code + 7-digit subscriber, grouped 3-2-2); it does
  not handle short numbers or extensions.
- Turkish-only (tr-TR). Azerbaijani and other Turkic languages
  differ in details — roadmap, not v1.

See `skills/turkish-format-check/references/formatting-rules.md`
for the reasoning behind each rule (all rules cite TDK), and
`skills/turkish-format-check/references/examples.md` for worked
before/after cases.

## Roadmap

- Azerbaijani (az-AZ) variant: same percent-before rule, different
  month names and phone formats.
- More ASCII-substitute words, gated by a false-positive audit
  (over-eager `s`→`ş` / `g`→`ğ` rewriting is a known trap — see
  TFC-10).
- `.mdc` auto-fix on save (Cursor hook).
- CI action: fail a PR when Turkish copy introduces a TFC error.
- Two-word city names in the postal-code rule (TFC-09).

## License

MIT. Persian version: [README-fa.md](README-fa.md).
