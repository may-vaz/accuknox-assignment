"""Row-level validation and normalisation for user records."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

# Pragmatic email check: one @, a dotted domain, no spaces. Full RFC 5322
# validation is not worth it; deliverability is proven by sending mail.
EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
MAX_NAME = 120
MAX_EMAIL = 254  # RFC 5321 path limit


@dataclass(frozen=True, slots=True)
class User:
    name: str
    email: str


class RowError(ValueError):
    pass


def normalise_name(raw: str | None) -> str:
    if raw is None:
        raise RowError("name is missing")
    name = unicodedata.normalize("NFC", raw)
    name = " ".join("".join(ch if ch.isprintable() else " " for ch in name).split())
    if not name:
        raise RowError("name is empty")
    if len(name) > MAX_NAME:
        raise RowError(f"name longer than {MAX_NAME} characters")
    # Values starting with = + - @ become formulas if this data is ever
    # exported back to a spreadsheet (CSV / formula injection).
    if name[0] in "=+-@\t\r":
        raise RowError("name starts with a formula character")
    return name


def normalise_email(raw: str | None) -> str:
    if raw is None:
        raise RowError("email is missing")
    email = raw.strip()
    if not email:
        raise RowError("email is empty")
    if len(email) > MAX_EMAIL:
        raise RowError("email too long")
    local, _, domain = email.rpartition("@")
    # Domains are case-insensitive. Local parts technically are not, but
    # virtually every provider treats them that way, so lower-case the whole
    # address for de-duplication.
    email = f"{local}@{domain}".lower()
    if not EMAIL_RE.fullmatch(email):
        raise RowError("email is not valid")
    return email


def validate_row(row: dict[str, str | None]) -> User:
    return User(name=normalise_name(row.get("name")), email=normalise_email(row.get("email")))
