"""Normalize phones and emails at the source boundary."""

import re
from typing import Optional

_NON_DIGITS = re.compile(r"\D")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+$")


def normalize_phone(raw: object) -> Optional[str]:
    """Return +7XXXXXXXXXX or None when the value is not a Russian number."""
    if raw is None:
        return None
    if not isinstance(raw, str):
        raw = str(raw)
    digits = _NON_DIGITS.sub("", raw)
    if len(digits) == 11 and digits.startswith("8"):
        digits = "7" + digits[1:]
    elif len(digits) == 10:
        digits = "7" + digits
    if len(digits) != 11 or not digits.startswith("7"):
        return None
    return f"+{digits}"


def normalize_email(raw: object) -> Optional[str]:
    """Trim and lowercase. Empty or malformed values are dropped."""
    if not isinstance(raw, str):
        return None
    email = raw.strip().lower()
    if not _EMAIL.match(email):
        return None
    return email
