# Annual tax tables (Sprint 860)

The W-2 / W-3 Reconciliation and Form 1099 tools apply built-in statutory figures. Each tax year's
figures live in `backend/tax_tables/ty<year>.py`: every figure with its citation, the URL it was read
from and the sentence that states it, plus a practitioner sign-off per tool.

## The rule

- A run on a built-in year needs that year's sign-off. Unsigned tables run behind the banner
  through **2026-12-15** (the council date) and are refused after it (`403 TAX_YEAR_NOT_SIGNED_OFF`).
- Form 1099 refuses a year after its latest table (`400 TAX_YEAR_NOT_AVAILABLE`). The 2025 table
  also serves every earlier year.
- W-2 refuses a year with no table, unless the caller supplies all eleven required figures (the API
  override; the web form cannot).
- CI (`backend/tests/test_tax_tables.py::test_this_seasons_tables_are_ready`) **warns from
  Nov 1** when that year's table is missing or unsigned, and **fails from Jan 1**.

## Users see the sources

Every figure is shown to users with its source (CEO decision 2026-12-05, the condition of the
practitioner sign-off):

- **Sources panel** on the W-2 / W-3 Reconciliation and 1099 Vendor Threshold Review pages: for the
  selected tax year, figure, value, the IRS document (link) and the quoted sentence, and the sign-off
  line. It reads `GET /audit/w2-reconciliation/sources` and `GET /audit/form-1099/sources`
  (`?tax_year=`; default the latest year a run can use) and follows the tax year chosen on the page.
- **Tax-year list** (Sprint 1134): `GET /audit/<tool>/supported-years` gives the pages the years that
  can be run, the built-in years awaiting sign-off (shown disabled) and, for 1099, three earlier years
  that use the 2025 figures.
- **CSV exports** end with a "Sources of statutory figures" block (figure, value, citation, URL,
  sentence, then the sign-off line). The first line is still the banner. A W-2 figure the request
  supplied itself is marked "Supplied with the request".
- **Banners** name who signed off which years.

So a `source_url` must open the document for **that** year, and the `excerpt` must be a sentence
that is actually in it. For a closed year, cite the archived edition
(`https://www.irs.gov/pub/irs-prior/<doc>--<year>.pdf`) — `ty2025.py` is the model — because the
live web pages (Tax Topic 751, the 1099 instructions) move on to the next year.

**Yearly figures must cite a versioned document** (Sprint 971, council O-10). A figure set anew
each year — the Social Security wage base, the 401(k) and SIMPLE limits and catch-ups, the HSA
limits, and from 2027 the indexed 1099 thresholds (`INDEXED_FROM` in the script) — must cite either
an edition whose URL names the year (`irs-prior/p15--2026.pdf`) or a numbered notice or revenue
procedure (`irs-drop/n-25-67.pdf`). A live page (`taxtopics/tc751`, `publications/p969`,
`instructions/...`, or the current-edition `irs-pdf/<doc>.pdf`) fails the check even while it still
matches, because in a few months it will state next year's figure. Figures fixed by statute (the
6.2% and 1.45% rates, the $200,000 Additional Medicare threshold, the $1,000 HSA catch-up, the $10
thresholds) may cite a live page: next year's page states them too.

Why: in December 2026 Tax Topic 751 changed to "For earnings in 2027 … $192,300", so the 2026 base
($184,500) cited a page that contradicted it, and the weekly check failed (#454). On 2026-12-16 the
2026 base was re-cited to Publication 15 (2026) (CEO-approved; the figure did not change).

## The weekly check (a checker, not a feeder)

`scripts/fetch_tax_tables.py` never writes a figure into code; a person writes `ty<year>.py` and a
practitioner signs off. `.github/workflows/tax-tables-fetch.yml` runs weekly October to January and on the 1st
of February to September (Sprint 975; those runs do step 1 only). The Render cron job that starts the daily
backup (`scripts/dispatch_backup.py`) also starts it on those days (its 02:17 UTC slot), because GitHub's scheduler runs late:

1. `--check-built-in`: for **every** year in `tax_tables.TABLES` (2025, 2026 and 2027 today, not only the
   newest), it reads each figure from the URL its table cites and compares it with the table. A
   figure that differs (exit 2), cannot be read (exit 1), or is a yearly figure citing a live page
   (exit 1, "Cites a live web page for a yearly figure") is posted to the issue
   **"Tax tables check"** and fails the run.
2. `--year <next year>`: reads next year's figures and posts them to the issue
   "Tax tables <year>" (the proposal for the new table). It is green once every figure is read and
   matches `ty<year>.py`; a figure it cannot read, or one that differs, fails the run.

The documents that get a new number or edition each year are in `KNOWN_SOURCES` in the script: the
retirement notice, the HSA procedure, the inflation revenue procedure (`threshold`) and Publication 15
(`p15`, `p15_nec`). Add the next year's there, or pass them to one run (`notice_url`, `hsa_url`,
`threshold_url`, `p15_url`). The indexed 1099 threshold is never read from the 1099 instructions: they are
continuous-use and go on stating the figure of the year they were written for.

When the check fails:

- **The source now states a different figure** (IRS correction): re-read the document, correct the
  table, re-run the Sprint 860 tests, and get a new sign-off for that year (update the date).
- **Not found / could not read**: usually the live page moved to the next year (e.g. Tax Topic 751
  now says "For earnings in 2027"). Point that year's figures at the archived edition for the year,
  update the `excerpt` to its wording, and re-run the check:
  `python scripts/fetch_tax_tables.py --check-built-in`.
- **Cites a live web page for a yearly figure**: re-cite it to the year's edition or the numbered
  notice before the page moves on. A new citation is shown to users, so it needs the practitioner's
  OK (the figure itself does not change, so the sign-off date stays).

Run it locally any time (needs `pypdf`): `python scripts/fetch_tax_tables.py --check-built-in`, or
`--year 2025` / `--year 2026` to read one year from its documents.

## Calendar

| When | Source | Figures |
|------|--------|---------|
| mid-October | SSA COLA announcement (`ssa.gov/oact/cola/cbb.html`; IRS Tax Topic 751 restates it — read it there, but cite the year's Publication 15 once it is out, mid-December) | Social Security wage base |
| ~November | IRS retirement-limits notice (e.g. Notice 2025-67) and news release | 401(k) deferral and catch-ups; SIMPLE deferral and catch-ups |
| ~May (prior year) | HSA revenue procedure (e.g. Rev. Proc. 2025-19) | HSA self-only and family |
| fixed | IRC §223(b)(3)(B); §3101; §3102(f) | HSA age-55 catch-up $1,000; SS 6.2%; Medicare 1.45%; Additional Medicare 0.9% over $200,000 |
| ~October | Inflation revenue procedure (e.g. Rev. Proc. 2026-35, "Payment Reporting Threshold"); Publication 15 restates it | 1099-NEC box 1, 1099-MISC boxes 1, 3 and 6, and 1099-INT box 1 for a trade or business (indexed from 2027) |
| Oct–Jan | IRS Instructions for Forms 1099-MISC and 1099-NEC; 1099-INT (continuous-use) | the thresholds that are not indexed ($10, $600) |
| **Nov 1** | — | yearly sign-off day, shared with the credentials rotation (`backup-restore.md` §6) |

## Adding a year

1. Copy the latest `ty<year>.py` to `ty<next>.py`; set `TAX_YEAR`.
2. Replace every figure from its source: value, citation, URL and the quoted sentence (the
   sentence must state the value as the source writes it, e.g. `$184,500`, `6.2%`). Draft IRS
   instructions do not count: leave `sources_final=False` until the final version is out.
3. Add the year to `TABLES` in `backend/tax_tables/__init__.py`.
4. Run `pytest tests/test_tax_tables.py tests/test_tax_figures_status.py`. The tests check
   that each excerpt states its value, that no figure falls, that every move over 10% is listed in
   `acknowledged_large_moves` with its reason, and the catch-up floors.
5. The banners name the tabulated years: copy the new text from the failing
   `test_frontend_banner_matches_backend` into `frontend/src/content/tax-figures.ts`.

## Sign-off record

| Year | Signed off | Sources read |
|------|------------|--------------|
| 2025 | Collin McGee, 2026-12-05 (both tools) | 2026-12-05 (2025 editions, archived URLs) |
| 2026 | Collin McGee, 2026-12-05 (both tools) | 2026-11-24 (1099-INT instructions re-read 2026-12-05: Rev. December 2026, same $10; wage base re-cited 2026-12-16 to Publication 15 (2026), same $184,500, CEO-approved) |
| 2027 | Collin McGee, 2026-12-28 (both tools; checked against the sources) | 2026-12-28 (Notice 2026-66, Rev. Procs. 2026-24 and 2026-35, Publication 15 (2027), 1099 instructions Rev. December 2026) |

The 1099-INT figure for interest paid in the course of a trade or business ($600 for 2025, $2,000 for 2026, $2,100
for 2027) was added after these sign-offs and confirmed by the practitioner on 2027-01-01. A figure added to a signed
year carries `needs_confirmation=True`, which marks it "Confirm" in every run, until the practitioner has checked it.

The pages and CSV exports say "signed off by Paciolus" (CEO decision 2027-01-01); the table above records who checked
the figures.

## Signing off

The practitioner checks each figure against its source (the URL and quoted sentence are in the file),
then records, per tool:

```python
sign_offs={
    "w2_reconciliation": SignOff(signed_off_by="Paciolus", signed_off_on=date(2026, 12, 5), sources_final=True),
    ...
}
```

(`from datetime import date` at the top of the file.) Also set `sources_read_on` on the table: the
day the figures were read from their sources (shown to users next to the sign-off).

A partial record (a name without a date, or with draft sources) fails `test_recorded_sign_offs_are_complete`. The banner then names the year as signed
off: update `tax-figures.ts` in the same commit.

## Not modelled

- The higher SIMPLE limits for employers with 25 or fewer employees, or that elect them
  (IRC §408(p)(2)(E)(i)): 2025 $17,600 deferral; 2026 $18,100 deferral, $3,850 age-50 catch-up;
  2027 $19,100 deferral, $3,850 age-50 catch-up. Such a plan is checked against the standard figures.
- The indexed 1099 threshold for 2028 and later: added as a new table when the IRS publishes it.
