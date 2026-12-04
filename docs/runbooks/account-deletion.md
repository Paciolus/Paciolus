# Account Deletion Runbook — weekly, manual (CO-5)

**Why this exists.** Terms §12.3 and DPA §6 promise that on termination "stored data is deleted within 30 days",
and the Privacy Policy promises to act on emailed deletion requests within 30 days. Self-service deletion
(Settings → Profile → Your Data) is immediate and needs nothing from us. **Everything else is manual:** no job
deletes anything (Sprint 888 finding; launch review CO-5). Until a job exists, run this checklist **every Monday**.
The first deadline that can fall due is 30 days after the first request or termination after launch.

Every deletion goes through one function, `services.account_erasure.erase_account` — the same code as
self-service. It removes the account and everything it owns, its shared-link files and firm logos in R2, and
cancels its Stripe subscription. Stripe keeps the payment records the law requires. Backups age out within about
90 days (30 daily + 3 monthly), which is how the DPA words it.

## 1. What counts as a termination

| Source | Where you see it | Deadline |
|---|---|---|
| The customer asks to close or delete the account | Email to support@ or privacy@ (needs the A2 mail forwarder; until it exists, nothing arrives) | 30 days from the email |
| We terminate under Terms §12.2 (violation, abuse, unpaid) | Your own decision — write it down the day you make it | 30 days from the decision |
| A Stripe dispute (`charge.dispute.created`) | **Not** a termination by itself: the webhook pauses the plan and drops the account to Free. It becomes one only if you decide to terminate (row above) | — |
| A cancelled or lapsed subscription | **Not** a termination: the account continues on Free | — |

## 2. Keep a register — outside the repository

A private note (e.g. in the books Drive folder), one row per case: date received/decided, how (email / our
decision), the account's **user ID**, due date (+30 days), date erased, row count returned. Keep email addresses
out of the register once erased; the user ID and dates are enough. The admin audit log keeps
`ACCOUNT_ERASED` with the erased user ID and row count, so the register and the log can be reconciled.

## 3. Weekly checklist (Monday)

1. Read support@ and privacy@ for closure/deletion requests since last Monday; add each to the register.
   Confirm the request came from the account's own email address before acting (reply to that address if not).
2. Add any account you decided to terminate.
3. For every open row: erase it (step 4) — do not wait for the deadline.
4. Record the date and row count; reply to the customer: "Your Paciolus account and its stored data have been
   deleted."

## 4. How to erase one account

You need a **superadmin** account on production. Grant it once, from a shell with production `DATABASE_URL`
(Render → `paciolus-api` → **Shell**): `python scripts/set_superadmin.py --email <your login email>`.

Then, from any terminal (bash; on Windows use Git Bash). The cookie jar holds your session; nothing is printed.

```bash
API=https://paciolus-api.onrender.com          # https://api.paciolus.com after Sprint 868
J=$(mktemp)
read -r -p "Admin email: " EMAIL; read -r -s -p "Password: " PW; echo
# JSON-encode the credentials: a quote or backslash in the password would break hand-built JSON.
EMAIL="$EMAIL" PW="$PW" python -c "import json,os;print(json.dumps({'email':os.environ['EMAIL'],'password':os.environ['PW']}))" \
  | curl -s -c "$J" -X POST "$API/auth/login" -H 'Content-Type: application/json' --data-binary @- \
    -o /dev/null -w 'login %{http_code}\n'
unset PW
CSRF=$(curl -s -b "$J" -c "$J" "$API/auth/csrf" | python -c "import sys,json;print(json.load(sys.stdin)['csrf_token'])")

# Find the user ID (search matches the email):
curl -s -b "$J" "$API/internal/admin/customers/?search=customer@example.com" | python -m json.tool

# Erase (answers {"erased": true, "rows": N}):
curl -s -b "$J" -X POST "$API/internal/admin/users/<USER_ID>/erase" -H "X-CSRF-Token: $CSRF"
rm -f "$J"
```

Answers: `404` no such user (already erased?); `409` the account cannot be erased as it stands — the message says
why: it owns an organization that still has other members (transfer or remove them first), it has entries in
an engagement someone else owns (agree with that owner what happens to the entries, then retry), or it is a
superadmin (revoke with `set_superadmin.py --revoke` first); `503` R2 or Stripe
failed. The account itself was not deleted, but read the message: if it says shared links, firm logos or
shared-link files "were removed", those **are already gone** (they are not restored) while the account and the rest
of its data remain. Save the full response in the register and retry later; the retry carries on from where it
stopped. The CSRF token lasts 30 minutes; fetch a new one after that.

Verified 2026-12-04 against a local backend (scratch database): login → `/auth/csrf` → customer search →
`POST /internal/admin/users/{id}/erase` → `{"erased":true,…}`, user row gone.

## 5. When a job replaces this

Sprint 888 follow-up: a scheduled job that erases accounts whose termination date is 30+ days old needs a
termination date stored on the account first. Until then this runbook is the control; keep it on the Monday list.
