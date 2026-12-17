"""Delete conversations older than each company's retention period (Settings > Privacy and retention).

    python -m scripts.purge_expired            # shows what WOULD be deleted, changes nothing
    python -m scripts.purge_expired --apply    # deletes it

A conversation's replies, notes and activity go with it. Its message number is never reused.
Corrections linked to it go too, so run `python -m ml.export_corrections` BEFORE this if you want to keep
them as training data (a company that switched off "Use our corrections to improve the model" is never exported).
Run it daily from a scheduler (a cron job, or Supabase's pg_cron calling this script's host). Every run that deletes
something writes one line to each company's audit trail.
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.company import Company
from app.models.message import Message
from app.services.audit import audit


def purge_expired(db: Session, apply: bool = False, now: datetime | None = None) -> list[tuple[str, int, int]]:
    """Returns [(company name, retention days, conversations affected)] for companies that have any."""
    now = now or datetime.now(timezone.utc)
    report = []
    for company in db.scalars(select(Company).order_by(Company.name)):
        cutoff = now - timedelta(days=company.data_retention_days)
        count = db.scalar(select(func.count()).select_from(Message).where(Message.company_id == company.id, Message.created_at < cutoff)) or 0
        if not count:
            continue
        report.append((company.name, company.data_retention_days, count))
        if apply:
            db.execute(delete(Message).where(Message.company_id == company.id, Message.created_at < cutoff))
            audit(db, company.id, None, "System", "security", "Deleted expired conversations", f"{count} conversations older than {company.data_retention_days} days")
    if apply:
        db.commit()
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--apply", action="store_true", help="really delete (the default only reports)")
    args = parser.parse_args()
    with SessionLocal() as db:
        report = purge_expired(db, apply=args.apply)
    if not report:
        print("Nothing is past its retention period.")
        return 0
    verb = "Deleted" if args.apply else "Would delete"
    for name, days, count in report:
        print(f"{verb} {count} conversation(s) from {name} (kept for {days} days)")
    if not args.apply:
        print("\nNothing was changed. Run again with --apply to delete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
