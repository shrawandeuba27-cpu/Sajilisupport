"""Turn agent corrections stored in Supabase into a training CSV.

    python -m ml.export_corrections --out data/corrections_export.csv
    python -m ml.export_corrections --out data/acme.csv --company-id <uuid> --since 2026-11-01

Then train on it together with your other labeled data:

    python -m ml.train --data data/labeled.csv data/corrections_export.csv --gold data/gold.csv

A message is exported when a human verified it ("Label is correct"), or when a human has given
BOTH a category and an urgency for it (from one correction or several; the latest value for each
wins). A field the agent never touched is not a human label, so it is never exported as one.
The CSV also carries the product category (ui_category), which `ml.train` uses for its optional
third model. Companies that switched off "Use our corrections to improve the model" are left out.

Privacy: this reads messages of every company unless you pass --company-id. Only train
on companies that agreed to it, and keep exports out of git (data/ is in .gitignore).
"""

import argparse
import csv
import sys
import uuid
from datetime import datetime
from pathlib import Path

from sqlalchemy import text

from app.core.database import engine


def export(out_path: Path, company_id: uuid.UUID | None = None, since: datetime | None = None) -> tuple[int, int]:
    """Returns (rows exported, messages skipped because a category or urgency was never human-set).

    Two kinds of rows are human labels:
      agent_confirmed   the agent pressed "Label is correct": the message's current labels are verified
      agent_correction  the agent changed the category and the urgency (a default urgency that followed
                        a category change is not stored as a correction, so it is not counted)
    A company that turned off "Use our corrections to improve the model" (Settings > Privacy) is left out."""
    c_filters, m_filters, params = [], [], {}
    if company_id:
        c_filters.append("c.company_id = :company_id")
        m_filters.append("m.company_id = :company_id")
        params["company_id"] = company_id
    if since:
        c_filters.append("c.created_at >= :since")
        m_filters.append("m.updated_at >= :since")
        params["since"] = since
    c_where = ("where " + " and ".join(c_filters)) if c_filters else ""
    m_and = "".join(f" and {f}" for f in m_filters)
    opted_in = "coalesce((s.privacy ->> 'useCorrections')::boolean, true)"

    latest = lambda column: f"""
        select distinct on (c.message_id) c.message_id, c.{column}
        from public.corrections c {c_where + (' and ' if c_where else 'where ')} c.{column} is not null
        order by c.message_id, c.created_at desc, c.id desc"""

    exported_sql = text(f"""
        with cat as ({latest('corrected_category')}), urg as ({latest('corrected_urgency')}), ui as ({latest('corrected_ui_category')})
        select t.message_id, t.raw_text, t.category, t.urgency, t.ui_category, t.source
        from (
          select m.id as message_id, m.company_id, m.created_at, m.raw_text,
                 m.predicted_category::text as category, m.predicted_urgency::text as urgency,
                 m.ui_category::text as ui_category, 'agent_confirmed' as source
          from public.messages m
          where m.label_confirmed {m_and}
          union all
          select m.id, m.company_id, m.created_at, m.raw_text,
                 cat.corrected_category::text, urg.corrected_urgency::text, ui.corrected_ui_category::text, 'agent_correction'
          from public.messages m
          join cat on cat.message_id = m.id
          join urg on urg.message_id = m.id
          left join ui on ui.message_id = m.id
          where not m.label_confirmed
        ) t
        left join public.company_settings s on s.company_id = t.company_id
        where {opted_in}
        order by t.created_at, t.message_id""")
    any_correction_sql = text(f"""
        select count(distinct c.message_id)
        from public.corrections c
        join public.messages m on m.id = c.message_id
        left join public.company_settings s on s.company_id = m.company_id
        {c_where + (' and ' if c_where else 'where ')} not m.label_confirmed and {opted_in}""")

    with engine.connect() as conn:
        rows = conn.execute(exported_sql, params).all()
        corrected_messages = conn.execute(any_correction_sql, params).scalar_one()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["message_id", "raw_text", "category", "urgency", "ui_category", "source"])
        for row in rows:
            writer.writerow([row.message_id, row.raw_text, row.category, row.urgency, row.ui_category or "", row.source])
    from_corrections = sum(1 for r in rows if r.source == "agent_correction")
    return len(rows), corrected_messages - from_corrections


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export agent corrections from Supabase as a training CSV.")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--company-id", type=uuid.UUID, help="only this company's corrections")
    parser.add_argument("--since", type=datetime.fromisoformat, help="only corrections on or after this date (YYYY-MM-DD)")
    args = parser.parse_args(argv)
    exported, skipped = export(args.out, args.company_id, args.since)
    print(f"Wrote {exported} labeled message(s) to {args.out}.")
    if skipped:
        print(f"Skipped {skipped} corrected message(s): the agent set only the category or only the urgency, so one label is not human-verified.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
