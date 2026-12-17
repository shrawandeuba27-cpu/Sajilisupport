"""Shapes and rules for the Settings screens. The JSON uses the same names the frontend uses (camelCase)."""

import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.ui import UI_CATEGORIES
from app.taxonomy import Category

URGENCY_TITLES = ("Critical", "High", "Medium", "Low")
DAYS = ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _time(value: str) -> str:
    if not _TIME.match(value):
        raise ValueError("use HH:MM, for example 09:00")
    return value


class WorkspaceSettings(Strict):
    name: str = Field(min_length=1, max_length=120)
    size: str = Field(pattern="^(small|medium|large)$")
    operation: str = Field(default="", max_length=200)
    timezone: str
    hoursStart: str
    hoursEnd: str
    workDays: list[str]
    digest: bool = False
    digestTime: str = "08:00"
    criticalEmail: bool = True
    quietOn: bool = False
    quietStart: str = "21:00"
    quietEnd: str = "07:00"

    @field_validator("name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("enter your workspace name")
        return v

    @field_validator("timezone")
    @classmethod
    def real_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError, OSError):
            raise ValueError("unknown time zone")
        return v

    @field_validator("hoursStart", "hoursEnd", "digestTime", "quietStart", "quietEnd")
    @classmethod
    def clock(cls, v: str) -> str:
        return _time(v)

    @field_validator("workDays")
    @classmethod
    def days(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("choose at least one working day")
        if any(d not in DAYS for d in v) or len(set(v)) != len(v):
            raise ValueError("working days must be from Sun to Sat, each once")
        return v

    @model_validator(mode="after")
    def closes_after_opens(self):
        if self.hoursEnd <= self.hoursStart:
            raise ValueError("closing time must be after opening time")
        return self


class TaxonomyEntry(Strict):
    name: str
    urgency: str = Field(pattern="^(Critical|High|Medium|Low)$")
    team: str = Field(min_length=1, max_length=60)
    locked: bool = False

    @field_validator("name")
    @classmethod
    def known(cls, v: str) -> str:
        if v not in UI_CATEGORIES:
            raise ValueError(f"unknown category {v!r}")
        return v


def validate_taxonomy(rows: list[dict]) -> list[dict]:
    parsed = [TaxonomyEntry.model_validate(r) for r in rows]
    names = [t.name for t in parsed]
    if sorted(names) != sorted(UI_CATEGORIES):
        raise ValueError("send every category exactly once")
    out = []
    for t in parsed:
        if t.name == "Fraud-Safety":
            # Deterministic safety override: never downgraded, never re-routed away from the safety team.
            if t.urgency != "Critical":
                raise ValueError("Fraud-Safety is always Critical")
            t = t.model_copy(update={"locked": True})
        else:
            t = t.model_copy(update={"locked": False})
        out.append(t.model_dump())
    return out


class Keywords(Strict):
    Critical: str = Field(default="", max_length=2000)
    High: str = Field(default="", max_length=2000)
    Medium: str = Field(default="", max_length=2000)
    Low: str = Field(default="", max_length=2000)


class Sla(Strict):
    firstResponse: dict[str, int]
    assignMode: str = Field(pattern="^(round-robin|least-open|manual)$")
    escalateAfter: int = Field(gt=0, le=525600)

    @field_validator("firstResponse")
    @classmethod
    def all_levels(cls, v: dict[str, int]) -> dict[str, int]:
        if set(v) != set(URGENCY_TITLES):
            raise ValueError("give a time for Critical, High, Medium and Low")
        if any(not (0 < m <= 525600) for m in v.values()):
            raise ValueError("every time must be more than 0 minutes")
        return v


class Privacy(Strict):
    retentionDays: str = Field(pattern="^(90|180|365|730)$")
    maskPhone: bool = False
    useCorrections: bool = True


class Notify(Strict):
    app: bool = True
    email: bool = False
    sms: bool = False


class Rule(Strict):
    enabled: bool = True
    threshold: int = Field(ge=0, le=100000)
    minutes: int | None = Field(default=None, gt=0, le=525600)
    notify: Notify = Notify()


RULE_IDS = ("critical-waiting", "fraud-flags", "sla-overdue", "unassigned", "source", "low-confidence")


def validate_rules(rules: dict) -> dict:
    if set(rules) != set(RULE_IDS):
        raise ValueError("send every alert rule: " + ", ".join(RULE_IDS))
    out = {}
    for rid, r in rules.items():
        parsed = Rule.model_validate(r)
        if rid == "unassigned" and parsed.minutes is None:
            raise ValueError("the unassigned rule needs minutes")
        out[rid] = parsed.model_dump(exclude_none=True)
    return out


def validate_category_map(m: dict) -> dict:
    valid = {c.value for c in Category}
    for k, v in m.items():
        if k not in valid:
            raise ValueError(f"unknown support category {k!r}")
        if v not in UI_CATEGORIES:
            raise ValueError(f"unknown product category {v!r}")
    return dict(m)


# --- issue clusters ---------------------------------------------------------------------------
class ClusterIn(Strict):
    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=60)
    name: str = Field(min_length=1, max_length=120)
    ui_category: str
    unit: str = Field(default="orders", pattern="^(orders|events|units|sessions)$")
    headline: str | None = Field(default=None, pattern="^sku$")
    hypothesis: str = Field(default="", max_length=500)
    reply_template: str = Field(default="", max_length=2000)
    keywords: list[str] = Field(default_factory=list, max_length=100)

    @field_validator("ui_category")
    @classmethod
    def known(cls, v: str) -> str:
        if v not in UI_CATEGORIES:
            raise ValueError(f"unknown category {v!r}")
        return v

    @field_validator("keywords")
    @classmethod
    def clean_keywords(cls, v: list[str]) -> list[str]:
        return [k.strip() for k in v if k.strip()][:100]


# --- ops numbers ---------------------------------------------------------------------------------
class Hub(Strict):
    city: str = Field(max_length=80)
    pos: list[float] = Field(min_length=2, max_length=2)


class Product(Strict):
    sku: str = Field(min_length=1, max_length=60)
    name: str = Field(max_length=160)
    seller: str = Field(max_length=160)
    units: int = Field(ge=0)
    price: float = Field(ge=0)


class Seller(Strict):
    name: str = Field(max_length=160)
    orders: int = Field(ge=0)
    sla: float = Field(ge=0)
    target: float = Field(ge=0)


class Totals(Strict):
    orders: int = Field(ge=0)
    events: int = Field(ge=0)
    units: int = Field(ge=0)
    sessions: int = Field(ge=0)


class Metrics(Strict):
    avgDeliveryDays: float = Field(ge=0, default=0)
    deliveryTarget: float = Field(ge=0, default=0)
    onTimeRate: float = Field(ge=0, le=100, default=0)
    paymentFailureRate: float = Field(ge=0, le=100, default=0)
    avgRefundDays: float = Field(ge=0, default=0)
    refundTarget: float = Field(ge=0, default=0)
    chargebackRate: float = Field(ge=0, le=100, default=0)
    returnRefundDays: dict[str, float] = Field(default_factory=dict)


class OpsIn(Strict):
    hubs: dict[str, Hub] = Field(default_factory=dict, max_length=200)
    hubCourier: list[tuple[str, str, int]] = Field(default_factory=list, max_length=2000)
    providers: list[tuple[str, int]] = Field(default_factory=list, max_length=100)
    products: list[Product] = Field(default_factory=list, max_length=5000)
    sellers: list[Seller] = Field(default_factory=list, max_length=5000)
    totals: Totals = Totals(orders=0, events=0, units=0, sessions=0)
    metrics: Metrics = Metrics()
    volumeFloor: int = Field(default=3000, ge=0)
