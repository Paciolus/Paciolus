# Dependency Decisions

> Documented risk acceptances and replacement assessments for dependencies
> flagged by automated or manual review. Each entry records the decision,
> rationale, and conditions for revisiting.

Last updated: 2026-12-23

---

## slowapi (accepted risk)

- **Version:** 0.1.10 (raised from 0.1.9 in Sprint 786b, 2026-10-22)
- **Status:** Low-frequency maintained upstream. Verified against PyPI's release history on
  2026-10-22: `0.1.7` 2022-11-28, `0.1.8` 2023-04-07, `0.1.9` 2024-02-05, **`0.1.10` 2026-06-13**.
  The 0.1.10 release landed during this repository's dormancy, after a two-year gap, and declares
  support through Python 3.13. The underlying `limits` library is actively maintained (v5.8.0).
- **Risk:** Reduced but not eliminated. A release in the last four months is evidence the wrapper
  layer is not abandoned, so a CVE against slowapi itself is now less likely to go unpatched
  forever — but a two-year gap preceded it, so "maintained" should be read as *low frequency*, not
  *responsive*. The structural mitigation is unchanged and is what the acceptance really rests on:
  the rate-limiting logic lives in `limits`, not in slowapi's ~200 lines of Starlette glue. A
  future Starlette major may still break middleware registration.
- **Alternatives assessed:**
  - `fastapi-limiter` 0.2.0 (Feb 2026) — actively maintained, but uses dependency-injection pattern incompatible with Paciolus's decorator-based `TieredLimit` + `ContextVar` system (123 decorator sites across 31 route files). Not a drop-in replacement.
  - Direct `limits` middleware — viable lowest-risk migration path documented in `docs/runbooks/rate-limiter-modernization.md`. Estimated effort: 3–4 sprints.
  - No maintained forks of slowapi exist on PyPI.
- **Decision:** Accept risk. Stay on slowapi, now at 0.1.10.
- **Accepted:** 2026-03-20 (re-affirmed 2026-10-22 on the corrected release data)
- **Revisit if:**
  - A CVE is filed against slowapi directly
  - `limits` library drops backward compatibility that slowapi depends on
  - A Starlette upgrade breaks slowapi's middleware registration
  - The canary tests in `backend/tests/test_rate_limit_slowapi_health.py` fail
- **Migration plan:** `docs/runbooks/rate-limiter-modernization.md`
- **Owner:** Engineering

---

## xlrd (legacy Excel .xls reader)

- **Version:** `xlrd==2.0.2`, exact pin in `backend/requirements.txt` (pre-launch order 24, Sprint 1023, 2026-12-23).
  It parses uploaded files, which is runtime surface under the file's PINNING RULE.
- **Why it was added:** `.xls` is a promised format (Terms, FAQ, homepage, plan notices, user guide, the Free plan's
  `formats_allowed`; CEO decision 3, 2026-12-23: keep it). No `.xls` reader had ever been listed in
  `requirements.txt`, so the production image could not read any `.xls`: `POST /audit/inspect-workbook`,
  `POST /audit/trial-balance` and the ledger tools answered 500 "Internal server error" to every real `.xls`.
- **Where it is used:** only through `backend/shared/xls_reader.py`, which names `engine="xlrd"` explicitly
  (`XLS_ENGINE`). Every pandas Excel read in application code passes `engine=` (enforced by
  `tests/test_xls_reader.py`); the `.xlsx` path stays on openpyxl with read_only / data_only / keep_vba=False /
  keep_links=False, unchanged.
- **Formula safety:** xlrd 2.x never evaluates a formula. A formula cell returns the value Excel cached when the file
  was saved (tested with a fixture whose cached value differs from what the formula would compute). xlrd 2.x reads
  only BIFF `.xls`, with no macro or external-link support.
- **Maintenance status:** low-frequency. Releases: 2.0.0 and 2.0.1 on 2020-12-11, then **2.0.2 on 2025-06-14**.
  Pure-Python wheel (`py2.py3-none-any`), so it installs on Linux (the Docker image) and Windows alike. BSD licence.
  The `.xls` format itself is frozen, so a slow release cadence matters less than for a living format.
- **Advisory status:** `pip-audit -r` on `xlrd==2.0.2`: "No known vulnerabilities found" (2026-12-23).
- **Deprecation:** pandas 3.1.2 deprecates its xlrd engine ("The xlrd engine is deprecated and will be removed in a
  future version. Use the calamine engine instead"). `shared/xls_reader.read_sheet` silences that one warning.
  The pandas minimum is xlrd 2.0.2.
- **Alternative assessed: python-calamine 0.11.0** (via pandas `engine="calamine"`), recommended by pandas. pip-audit
  clean; cp312 wheels for manylinux x86_64 and win_amd64; returns cached formula values (same fixture). **Rejected on
  peak memory.** On a full BIFF8 sheet (65,536 rows including the header, 20 columns, 14.7 MB), read through
  `pd.read_excel` in a fresh process (Windows, peak working set above the process baseline): xlrd 2.0.2 **~103 MB**,
  calamine **~172 MB**. Reading only the sheet dimensions: xlrd ~64 MB, calamine ~145 MB. calamine was about three
  times faster (0.7 s against 2.1 s), but the condition was "no more peak memory than xlrd".
- **Decision:** use xlrd 2.0.2.
- **Revisit if:**
  - pandas removes the xlrd engine (pinning pandas keeps it until a deliberate bump; the bump then needs this
    decision re-made, probably moving to calamine and re-measuring memory)
  - a CVE is filed against xlrd
  - python-calamine's peak memory on the 65,536-row measurement drops to xlrd's or below
- **Dev-only companion:** `xlwt==1.3.0` in `backend/requirements-dev.txt` writes the `.xls` test fixtures
  (`scripts/generate_xls_fixtures.py`). Unmaintained (last release 2017-08-22), BSD licence, pip-audit clean
  (2026-12-23). Never imported by application code (`tests/test_xls_fixtures.py`).
- **Owner:** Engineering
