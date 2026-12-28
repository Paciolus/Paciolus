#!/usr/bin/env python3
"""Seed the deterministic end-to-end test account into a local, throwaway database.

Sprint 889 (CEO brief 14H, review TQ-16): the Playwright job starts its own backend on a fresh
SQLite file, so an account kept in repository secrets never existed there and both specs skipped.
This creates one verified Solo user with fixed credentials. The credentials are not secrets: they
exist only in the CI runner's temporary database.

With ``E2E_FIRM_USER`` set it also seeds a Professional firm (that owner, same password, one member
and a few tool runs) for ``frontend/e2e/team-dashboard.spec.ts`` (Sprint 1082).

Run from ``backend/`` (it imports the app's modules):

    E2E_USER=... E2E_PASS=... python ../scripts/seed_e2e_user.py

Refuses to run against anything but a local SQLite database, or in production mode.
"""

from __future__ import annotations

import os
import sys


def seed_firm(db, owner_email: str, password_hash: str) -> None:
    """A Professional firm with known usage: owner 2 AP + 1 TB runs, member 1 TB run (one AP run failed)."""
    from datetime import UTC, datetime, timedelta

    from models import User, UserTier
    from organization_model import Organization, OrganizationMember, OrgRole
    from shared.tool_run_recorder import maybe_record_tool_run
    from subscription_model import Subscription, SubscriptionStatus

    if db.query(User).filter(User.email == owner_email).first():
        return  # seeded already: a second set of runs would change the numbers
    start = datetime.now(UTC).replace(tzinfo=None) - timedelta(days=1)
    people = {
        OrgRole.OWNER: User(email=owner_email, name="Olive Owner"),
        OrgRole.MEMBER: User(email=f"member-{owner_email}", name="Max Member"),
    }
    for user in people.values():
        user.hashed_password = password_hash
        user.is_active = user.is_verified = True
        user.tier = UserTier.PROFESSIONAL
        db.add(user)
    db.flush()
    owner, member = people.values()
    sub = Subscription(user_id=owner.id, tier="professional", status=SubscriptionStatus.ACTIVE)
    sub.current_period_start, sub.current_period_end = start, start + timedelta(days=30)
    db.add(sub)
    db.flush()
    org = Organization(name="Seeded Firm LLP", slug="e2e-firm", owner_user_id=owner.id, subscription_id=sub.id)
    db.add(org)
    db.flush()
    for role, user in people.items():
        user.organization_id = org.id
        db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=role))
    db.commit()
    for user, tool, ok in (
        (owner, "ap_testing", True),
        (owner, "ap_testing", False),
        (owner, "trial_balance", True),
        (member, "trial_balance", True),
    ):
        maybe_record_tool_run(db, None, user.id, tool, ok, consumes_upload=True)


def main() -> int:
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("sqlite:///"):
        print(
            "seed_e2e_user: refusing — DATABASE_URL is not a local SQLite file",
            file=sys.stderr,
        )
        return 2
    if os.environ.get("ENV_MODE", "development") == "production":
        print("seed_e2e_user: refusing — ENV_MODE is production", file=sys.stderr)
        return 2
    email = os.environ["E2E_USER"]
    password = os.environ["E2E_PASS"]

    sys.path.insert(0, os.getcwd())
    from auth import hash_password
    from database import SessionLocal, init_db
    from models import User, UserTier

    init_db()
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user is None:
            user = User(
                email=email,
                name="E2E Test User",
                hashed_password=hash_password(password),
            )
            db.add(user)
        user.hashed_password = hash_password(password)
        user.is_active = True
        user.is_verified = True
        user.tier = UserTier.SOLO
        db.commit()
        print(f"seed_e2e_user: ready ({email})")
        if firm_owner := os.environ.get("E2E_FIRM_USER"):
            seed_firm(db, firm_owner, hash_password(password))
            print(f"seed_e2e_user: firm ready ({firm_owner})")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
