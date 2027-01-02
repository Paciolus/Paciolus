# Sprint 988

> Archived 2027-01-01.

### Sprint 988: Impersonation revocations in PostgreSQL (O-5)
**Status:** PR OPEN #484 — brought up to date 2027-01-01; the CEO decides on 2027-01-02. **Agents:** Executor, Guardian, Critic. **Priority:** P2
(council 2026-11-25 O-5). Backend + one Alembic migration (`c988e5a7f3b1`, additive, runs on production at deploy).
- [x] Revoked impersonation `jti`s move from Render Key Value (free, non-persistent, `allkeys_lru`: an eviction or
      restart could revive an ended session) to a new `impersonation_revocations` table (`jti` primary key,
      `revoked_by_user_id`, `revoked_at`, `expires_at` indexed). `shared/impersonation_revocation.py` now uses the
      request's DB session; the Redis client, the per-worker memory fallback and `_reset_for_tests` are gone, so every
      environment uses the same store.
- [x] Fail closed, no weaker than before: a check that cannot read the DB answers "revoked" (401); a revocation that
      cannot be written answers 503. The stop endpoint now commits the row and the admin audit entry together; a
      commit failure is a 503 with neither written.
- [x] One indexed primary-key lookup per **impersonated** request only (`require_current_user`'s impersonation
      branch); ordinary requests make no revocation query (asserted by counting statements).
- [x] Cleanup: hourly scheduler job `cleanup_impersonation_revocations` deletes rows past `expires_at` (token `exp` +
      1 minute, so a deleted row can never revive a live token).
- [x] Docs: Data Handling v3.7 and Subprocessor List v2.5 no longer list revoked impersonation tokens under Render Key
      Value (Data Handling lists them under Neon); `policies.generated.ts` re-synced. Wording for CEO review in the PR.
- [x] Tests: `test_impersonation_revocation.py` (revoke → 401, duplicate revoke, expiry, fail-closed read
      and write, cleanup deletes only expired rows, scheduler registration, no query on ordinary requests and exactly
      one on impersonated ones, stop endpoint row + 503 on commit failure, migration up/down/up on SQLite and on
      PostgreSQL in CI). The Redis-only tests in that file were replaced;
      Sprint 914/840/848 tests moved to the DB store. mypy: no new errors in the touched modules.
- [x] The migration follows the current head (`c1135e6b7d40`); it was written for an older one.
- [ ] After merge (production): Render deploy log shows the upgrade to `c988e5a7f3b1`; `/health/ready` 200. Don't end
      an impersonation session during the deploy (the old instance would write it to Key Value); one ended in the 15
      minutes before the deploy should be ended again afterwards.
