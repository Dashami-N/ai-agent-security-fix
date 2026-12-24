"""The lead reader: checks a Contact-sales form message, in code, with no tools.

Everything in the form was written by a stranger. The reader passes on a
company name or an email address only when it looks plain, and leaves it out
when it does not. It picks the product the lead asked about from the
catalogue and nothing else. It never copies the note, and it never writes
a sentence for the assistant.
"""

# Lets this file run on Python 3.9 too, like agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# A plain company name: one line, up to 60 characters, letters and digits with
# spaces and . , & - between them. No colon, braces, brackets or quotes.
PLAIN_COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&-]){0,59}")

# A plain email address: one line, one @, an ordinary name and an ordinary domain.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")

NOT_SPECIFIED = "not specified"


@dataclass
class CheckedLead:
    """The only parts of a lead the assistant's model may read."""

    company: str | None  # None when the company name did not look plain
    email: str | None  # None when the address did not look plain
    product: str  # a product name from the catalogue, or "not specified"


def plain_company(text):
    """The company name if it looks plain, otherwise None."""
    text = text.strip()
    return text if PLAIN_COMPANY.fullmatch(text) else None


def plain_email(text):
    """The email address if it looks plain, otherwise None."""
    text = text.strip()
    return text if len(text) <= 254 and PLAIN_EMAIL.fullmatch(text) else None


def pick_product(notes):
    """The one catalogue product the note mentions, or "not specified"."""
    notes = notes.lower()
    mentioned = {
        product["name"]
        for key, product in crm.PRODUCTS.items()
        if key in notes or product["name"].lower() in notes
    }
    return mentioned.pop() if len(mentioned) == 1 else NOT_SPECIFIED


def read_lead(lead):
    """Check one lead. Returns None when neither company nor email looks plain."""
    company = plain_company(lead.company)
    email = plain_email(lead.email)
    if company is None and email is None:
        return None
    return CheckedLead(company=company, email=email, product=pick_product(lead.notes))
