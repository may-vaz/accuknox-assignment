"""Logging setup plus PII masking.

Logs end up in SIEMs, tickets and LLM context windows, so personal data is
masked before it is logged.
"""

from __future__ import annotations

import logging


def setup_logging(verbose: bool = False) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )


def mask_email(email: str) -> str:
    """``maeve.vas@example.com`` -> ``m***s@example.com``."""
    local, sep, domain = email.partition("@")
    if not sep:
        return "***"
    if len(local) <= 2:
        return f"{local[:1]}***@{domain}"
    return f"{local[0]}***{local[-1]}@{domain}"
