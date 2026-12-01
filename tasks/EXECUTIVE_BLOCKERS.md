# Executive Blockers

> Long-lived items requiring CEO, legal, or security decisions.
> These are not sprint work — separating them keeps the active work queue clean.
> See also: [`tasks/ceo-actions.md`](ceo-actions.md) for tactical CEO action items.

---

## Active (CEO-gated, in launch path)

These items are **tracked in [`ceo-actions.md`](ceo-actions.md)** — this file keeps a one-line pointer so they're visible in the executive-blockers view without duplicating checklists that would drift.

| Item | Canonical location |
|------|---------------------|
| **Sprint 447 — Stripe Production Cutover** | [`ceo-actions.md` Phase 4.1](ceo-actions.md#41-stripe-production-cutover) (also in "This Week's Action Map" → Afternoon 2) |
| **Terms of Service v2.0 — legal sign-off** | [`ceo-actions.md` Phase 4.2](ceo-actions.md#42-legal--policy-placeholders) |
| **Privacy Policy v2.0 — legal sign-off** | [`ceo-actions.md` Phase 4.2](ceo-actions.md#42-legal--policy-placeholders) |
| **Security Policy §12 — emergency contact phone** | [`ceo-actions.md` Phase 4.2](ceo-actions.md#42-legal--policy-placeholders) |

---

## Resolved Decisions

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-12-01 | **Launch date is a goal, not hard.** 2026-12-15 stays the target; the A1 iPhone session check decides public launch vs private beta; Phase 4.3 hard checkpoint 2026-12-08. | The date tracks a tax-calendar event, not an external commitment (launch review T-4). |
| 2026-12-01 | **Refund at launch: the live Terms' 30-day money-back guarantee stands.** The 2026-11-30 policy below goes to counsel for a later Terms version. | Already published and binding; a conversion lever for an annual buyer; no counsel rush (launch review T-3). Supersedes the 2026-11-30 row for launch. |
| 2026-11-30 | **Backup retention 30 daily + 3 monthly** (was 12 monthly); the DPA will say "removed from backups within 90 days" (counsel words it). | The draft DPA promised deletion within 30 days of termination, which 12 months of backups contradicted. Shortening makes the promise true and holds less data. Sprint 902. |
| 2026-11-30 | **Refund policy:** monthly — cancel anytime, access to period end, no partial refunds; annual — full refund within 14 days. | Simple, common terms; counsel confirms the wording. |
| 2026-11-30 | **Stripe Billing Portal: plan switching off** at live cutover. | Only Solo is sold at launch. Set in the Stripe dashboard (the app passes no portal configuration). |
| 2026-11-30 | **Holds:** stripe 17 until live checkout is verified; gunicorn 27 and the completed-engagement guard (Sprint 876) after launch; no paid Key Value; no second Render instance until the load test. | Avoid changing billing or the server two weeks before launch; costs only when the data asks for them. |
| 2026-10-19 | **Off-provider `pg_dump` → R2 backup ships before launch.** Neon PITR alone is not sufficient. *(Revised the same day — the first version deferred it.)* | The initial rationale claimed Zero-Storage meant no client financial data was persisted. **That was wrong.** `diagnostic_summaries` holds aggregate F/S totals, `uncorrected_misstatements` holds account names with DR/CR and amounts, and `analytical_expectations` holds expected and actual values — i.e. auditor workpaper content, not scaffolding. With no date pressure, a provisioned bucket and ~half a day of work, deferral is indefensible. See Sprint 778; the related policy contradiction is Sprint 783. |
| 2026-10-19 | **Review gate removed from `main`.** All 12 required status checks retained. | GitHub forbids self-approval, so a 1-review rule is unsatisfiable solo and was being cleared with `--admin`, which also bypasses the status checks. Removing it makes CI the real, unbypassed gate. |

---

## 🗄️ Deferred — SOC 2 (Revisit When Needed)

> All items below deferred per CEO directive (2026-03-23). Not legally required for launch.
> Engineering scaffolding remains in codebase. Activate when enterprise demand materializes.

| Sprint | Item | Status |
|--------|------|--------|
| 463 | SIEM / Log Aggregation (Grafana Loki) | **Scheduled 2026-04-24 as Sprint 716** — reframed from SOC 2 SIEM to free-tier ops tooling on Grafana Cloud Free. Tracked in [`tasks/todo.md`](todo.md) Active Phase. CEO blocker: Grafana Cloud signup. |
| 464 | Cross-Region DB Replication (pgBackRest to S3) | Decision made, sprint not yet scheduled. Note: Phase 4.4's daily `pg_dump` → S3 already covers launch-grade DR; pgBackRest is continuous WAL streaming for enterprise cross-region requirements. |
| 466 | Secrets Vault Backup (AWS Secrets Manager) | Decision made, sprint not yet scheduled |
| 467 | External Penetration Test | Deferred — budget not available. **Revisit trigger:** ~Month 2–3 post-launch once subscription revenue establishes the $5K–30K budget line. Council Review 2026-04-16 flagged this as the highest-value SOC 2 precursor once it becomes financeable. |
| 468 | Bug Bounty Program | Deferred — existing VDP sufficient |
| 469 | SOC 2 Auditor + Observation Window | Deferred — not needed for launch. Activate when a qualifying enterprise prospect asks for the report. |

---

*Last revised: 2026-11-30 — CEO decisions of 2026-11-30 added to Resolved Decisions. Previously: 2026-04-24 — Sprint 463 (Grafana Loki) reclassified and scheduled as Sprint 716 per CEO directive (defer SOC 2 + paid items, do anything free). 464/466/467/468/469 remain deferred.*
