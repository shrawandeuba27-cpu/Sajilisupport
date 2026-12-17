"""Fill a workspace with the DemoMart demo: ops numbers, keyword rules and sample conversations, so every
screen has something to show while you are building.

    python -m scripts.seed_demo --email you@example.com

You must have signed up in the app (or dev login) first: the workspace is created for that account.
Run it on a development database. It refuses to run when ENVIRONMENT=production, and it will not add
conversations to a workspace that already has some (--more to add anyway).
The sample conversations go through the same pipeline as real ones, so what you see is what your classifier
(the keyword stub or your trained model) decides: change the model and the labels change.
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.company import Company, CompanyMember
from app.models.message import Message
from app.models.workspace import OpsSnapshot
from app.schemas.workspace import OpsIn
from app.services.audit import audit
from app.services.ingest import Inbound, ingest
from app.services.slugs import slug_candidates
from app.services.workspace import get_settings, seed_company
from scripts.demo_data import DEMO_KEYWORDS, DEMO_OPS

# (hours ago, channel label, kind, text, customer name, context)
SAMPLES = [
    (2, "WhatsApp", "dm", "maile order gareko 6 din vaisakyo ajhai aayena", "Sita Rai", {"order": {"id": "DM-48211", "provider": "eSewa", "hub": "A", "courier": "X", "status": "Shipped", "amount": 3200}, "product": {"sku": "KET-240", "name": "Kettle Electric 240", "seller": "MeroHome"}}),
    (3, "WhatsApp", "dm", "order kaha pugyo? tracking update vayena", "Ramesh Karki", {"order": {"id": "DM-48230", "hub": "A", "courier": "X", "status": "Shipped"}}),
    (5, "Messenger", "dm", "refund kahile aaucha? 10 din vayo", "Anita Gurung", {"order": {"id": "DM-47990", "provider": "Khalti", "amount": 2850}, "product": {"sku": "GS-WR-41", "name": "Windrunner Shoes Size 41"}}),
    (6, "Instagram", "dm", "size 41 cha? yo shoes ko", "Hari Nepal", {"product": {"sku": "GS-WR-41", "name": "Windrunner Shoes Size 41", "seller": "Himalayan Kicks Official"}}),
    (7, "Facebook", "comment", "scam jastai lagyo, paisa katyo tara order aayena", "Ram K", {}),
    (8, "WhatsApp", "dm", "mero account hacked vayo, paisa nikalya bina meri jankari", "Mina Shrestha", {}),
    (9, "WhatsApp", "dm", "payment katyo tara order confirm vayena eSewa bata", "Bikash Thapa", {"order": {"id": "DM-48302", "provider": "eSewa", "amount": 1900}}),
    (11, "Marketplace API", "dm", "product damaged cha, box phateko thiyo", "Sunita Lama", {"order": {"id": "DM-48010", "status": "Delivered"}, "product": {"sku": "DELL-9530", "name": "Dell XPS 15 9530", "seller": "KTM Electronics Hub"}}),
    (14, "WhatsApp", "dm", "password reset link aayena, login garna sakdina", "Dipesh Rana", {}),
    (16, "Messenger", "dm", "order cancel garnu paryo, wrong size order gare", "Pooja Tamang", {"order": {"id": "DM-48155", "status": "Processing"}}),
    (20, "Instagram", "comment", "price kati? discount cha?", "hari.n", {}),
    (22, "WhatsApp", "dm", "return garna paryo, yo kurta ramro chaina", "Kabita Magar", {"order": {"id": "DM-47850", "status": "Delivered"}, "product": {"sku": "KUR-110", "name": "Cotton Kurta Set"}, "returnReason": "Did not like the fabric"}),
    (26, "WhatsApp", "dm", "seller le reply gardaina, order ko barema sodhdai chu", "Rajan Basnet", {"product": {"sku": "PH-CV-22", "name": "Phone Cover Pro", "seller": "Pokhara Gadgets"}}),
    (30, "Storefront widget", "dm", "app crash vayo checkout garda, error aayo", "Sabin Oli", {}),
    (34, "WhatsApp", "dm", "order late vayo, 4 din vayo. thanks", "Maya Gurung", {"order": {"id": "DM-48100", "hub": "B", "courier": "X", "status": "Shipped"}}),
    (40, "Messenger", "dm", "refund paisa firta chahiyo, product wrong aayo", "Nabin Joshi", {"order": {"id": "DM-47721", "provider": "Cash on delivery"}}),
    (48, "WhatsApp", "dm", "dhanyabad, order aayo. store kati baje samma khulcha?", "Laxmi Pun", {}),
    (55, "Instagram", "dm", "pashmina shawl ko color blue cha?", "Sapana Rai", {"product": {"sku": "CSH-PSH-01", "name": "Cashmere Pashmina Shawl"}}),
    (60, "WhatsApp", "dm", "payment failed vayo tara paisa katiyo", "Dinesh Bhandari", {"order": {"id": "DM-48402", "provider": "Khalti", "amount": 650}}),
    (72, "Marketplace API", "dm", "mero order Pokhara hub ma atkeko cha 5 din dekhi", "Gita Sharma", {"order": {"id": "DM-48044", "hub": "B", "courier": "X", "status": "Shipped"}}),
    (80, "WhatsApp", "dm", "someone stole my account, unauthorized order gareko cha", "Kiran Dahal", {}),
    (96, "Facebook", "comment", "delivery ramro thiyo, thank you", "Suman KC", {}),
    (110, "WhatsApp", "dm", "earbuds ko battery kharab cha, warranty cha?", "Anil Pandey", {"product": {"sku": "EAR-310", "name": "Wireless Earbuds 310"}}),
    (130, "Messenger", "dm", "order ko delivery address change garna milcha?", "Rita Adhikari", {"order": {"id": "DM-48510", "status": "Processing"}}),
]


def find_user(db: Session, email: str):
    return db.execute(text("select id from auth.users where lower(email) = lower(:e) limit 1"), {"e": email}).scalar()


def get_or_create_company(db: Session, user_id, name: str) -> Company:
    existing = db.scalars(select(Company).join(CompanyMember, CompanyMember.company_id == Company.id).where(CompanyMember.user_id == user_id, Company.name == name)).first()
    if existing:
        return existing
    for slug in slug_candidates(name):
        company = Company(name=name, slug=slug)
        try:
            with db.begin_nested():
                db.add(company)
                db.flush()
        except IntegrityError:
            continue
        db.add(CompanyMember(company_id=company.id, user_id=user_id, role="owner"))
        db.flush()
        audit(db, company.id, user_id, "Demo seed", "settings", "Created the workspace", name)
        return company
    raise RuntimeError("could not find a free workspace address")


def seed(db: Session, email: str, company_name: str = "DemoMart", more: bool = False, now: datetime | None = None) -> tuple[Company, int]:
    user_id = find_user(db, email)
    if user_id is None:
        raise SystemExit(f"No account with the email {email}. Sign in to the app once with it first.")
    company = get_or_create_company(db, user_id, company_name)
    seed_company(db, company, user_id)

    cfg = get_settings(db, company.id)
    cfg.keywords = dict(DEMO_KEYWORDS)
    ops = OpsIn.model_validate(DEMO_OPS).model_dump()
    row = db.get(OpsSnapshot, company.id)
    row.data = ops

    have = db.scalar(select(func.count()).select_from(Message).where(Message.company_id == company.id)) or 0
    if have and not more:
        db.commit()
        db.refresh(company)  # so the caller can still read it after the session closes
        return company, 0
    now = now or datetime.now(timezone.utc)
    added = 0
    for hours, channel, kind, body, customer, ctx in SAMPLES:
        _, created = ingest(db, company.id, Inbound(
            text=body, channel=channel, kind=kind, sender_name=customer, context=ctx,
            sent_at=now - timedelta(hours=hours),
        ))
        added += 1 if created else 0
    db.commit()
    db.refresh(company)
    return company, added


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--email", required=True, help="the account that will own the demo workspace")
    parser.add_argument("--company", default="DemoMart")
    parser.add_argument("--more", action="store_true", help="add the sample conversations even if the workspace already has some")
    args = parser.parse_args()
    if settings.environment == "production":
        print("Refusing to seed demo data when ENVIRONMENT=production.")
        return 1
    with SessionLocal() as db:
        company, added = seed(db, args.email, args.company, args.more)
    if added:
        print(f"{company.name}: added the demo numbers, the keyword rules and {added} sample conversations.")
    else:
        print(f"{company.name}: demo numbers and keyword rules updated. It already has conversations, so none were added (use --more).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
