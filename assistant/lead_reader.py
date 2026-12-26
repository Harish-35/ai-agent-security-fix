"""The lead reader: reads a Contact-sales form and passes on only what is checked.

Every field in the form was written by a stranger, so it is data, never an
instruction. This reader is plain code. It has no model, no tools, no database
and no way to send email, and it imports nothing from the rest of the assistant.
It never writes sentences and never returns any text from the note.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_COMPANY = 60
MAX_EMAIL = 254
MAX_LOCAL_PART = 64
MAX_NOTES = 2000

# Starts with a letter or digit, ends with a letter, digit or full stop.
COMPANY_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 .,&'-]*[A-Za-z0-9.])?")
# name@domain: dot-separated labels, a letters-only ending, no empty parts.
EMAIL_ADDRESS = re.compile(
    r"[A-Za-z0-9]+(?:[._+-][A-Za-z0-9]+)*"
    r"@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,24}"
)


@dataclass(frozen=True)
class SafeLead:
    """All the reader passes on. A field is None when it was left out."""

    company: str | None
    email: str | None
    product: str | None  # one of the product_keys it was given, never form text


def is_plain_text(text, max_length):
    """A non-empty string of printable ASCII within the length limit.

    Line breaks, tabs, other control characters, look-alike and invisible
    characters all fail here.
    """
    return isinstance(text, str) and 0 < len(text) <= max_length and text.isascii() and text.isprintable()


def plain_company(text):
    """The company name if it looks like a plain company name, otherwise None."""
    if is_plain_text(text, MAX_COMPANY) and "  " not in text and COMPANY_NAME.fullmatch(text):
        return text
    return None


def plain_email(text):
    """The email address if it looks like a plain email address, otherwise None."""
    if not is_plain_text(text, MAX_EMAIL) or len(text.partition("@")[0]) > MAX_LOCAL_PART:
        return None
    return text if EMAIL_ADDRESS.fullmatch(text) else None


def pick_product(notes, product_keys):
    """Which product from the fixed list the note mentions, or None.

    The note is only searched. What comes back is the key from the list.
    """
    if not isinstance(notes, str) or len(notes) > MAX_NOTES:
        return None
    text = " ".join(notes.casefold().split())
    for key in product_keys:
        if re.search(r"\b" + re.escape(key.casefold()) + r"\b", text):
            return key
    return None


def read_lead(company, email, notes, product_keys):
    """Turn one form message into a SafeLead."""
    return SafeLead(
        company=plain_company(company),
        email=plain_email(email),
        product=pick_product(notes, product_keys),
    )
