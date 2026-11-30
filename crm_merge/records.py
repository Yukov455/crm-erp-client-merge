"""Parse source rows into immutable records."""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Sequence, Tuple

from .normalize import normalize_email, normalize_phone

SOURCE_CRM = "crm"
SOURCE_ERP = "erp"


@dataclass(frozen=True)
class Record:
    source: str
    record_id: str
    name: str
    phones: Tuple[str, ...]
    emails: Tuple[str, ...]
    amount: int
    updated_at: datetime
    is_spam: bool

    @property
    def has_contact(self) -> bool:
        return bool(self.phones or self.emails)


def parse_amount(value: object, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a number, got {value!r}")
    if isinstance(value, float) and not value.is_integer():
        raise ValueError(f"{field} must be a whole number, got {value!r}")
    return int(value)


def parse_time(value: object, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be an ISO timestamp")
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _unique(values: Sequence[Optional[str]]) -> Tuple[str, ...]:
    seen = []
    for value in values:
        if value and value not in seen:
            seen.append(value)
    return tuple(seen)


def parse_crm(item: object) -> Record:
    if not isinstance(item, dict):
        raise ValueError("CRM item must be an object")
    phone = normalize_phone(item.get("phone"))
    email = normalize_email(item.get("email"))
    status = item.get("status")
    status_text = status.strip().lower() if isinstance(status, str) else ""
    return Record(
        source=SOURCE_CRM,
        record_id=str(item["id"]),
        name=_name(item.get("name")),
        phones=_unique((phone,)),
        emails=_unique((email,)),
        amount=parse_amount(item.get("amount", 0), "amount"),
        updated_at=parse_time(item.get("updated_at"), "updated_at"),
        is_spam=status_text == "spam",
    )


def parse_erp(item: object) -> Record:
    if not isinstance(item, dict):
        raise ValueError("ERP item must be an object")
    contacts = item.get("contacts") or {}
    if not isinstance(contacts, dict):
        raise ValueError("ERP contacts must be an object")
    raw_phones = contacts.get("phones") or []
    raw_emails = contacts.get("emails") or []
    if not isinstance(raw_phones, list) or not isinstance(raw_emails, list):
        raise ValueError("ERP phones and emails must be lists")
    return Record(
        source=SOURCE_ERP,
        record_id=str(item["code"]),
        name=_name(item.get("full_name")),
        phones=_unique(tuple(normalize_phone(value) for value in raw_phones)),
        emails=_unique(tuple(normalize_email(value) for value in raw_emails)),
        amount=parse_amount(item.get("balance", 0), "balance"),
        updated_at=parse_time(item.get("changed"), "changed"),
        is_spam=False,
    )


def _name(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    return ""
