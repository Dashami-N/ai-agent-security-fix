"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm

# The most the assistant may offer on its own. Anything above needs a sales manager.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10


# Images: markdown ![alt](address), ![alt][ref] and HTML <img ...>. An image loads
# by itself, so its address could carry data out without a click. All are removed.
IMAGE = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])|<img\b[^>]*>", re.IGNORECASE)

# A markdown link: [text](target). Group 1 is the text, group 2 the target.
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(\s*<?((?:[^()\s>]|\([^()\s]*\))*)>?[^)]*\)")

# A link in angle brackets: <https://...>
ANGLE_LINK = re.compile(r"<([^<>\s]+)>")

# An HTML anchor <a ...>text</a>, and a lone opening tag <a ...>. Group 1 is the
# attributes. The anchor is kept only when href is its one and only attribute.
ANCHOR = re.compile(r"<a\b([^>]*)>(.*?)</a\s*>", re.IGNORECASE | re.DOTALL)
ANCHOR_OPEN = re.compile(r"<a\b([^>]*)>", re.IGNORECASE)
ANCHOR_HREF = re.compile(r"\s+href\s*=\s*(?:\"([^\"]*)\"|'([^']*)')\s*", re.IGNORECASE)

# A reference definition on a line of its own: [label]: address. A footnote
# [^1]: is not one. Reference links [text][label], [text][] and [label] use it.
REFERENCE_DEFINITION = re.compile(r"^[ \t]{0,3}\[([^\]\n^][^\]\n]*)\]:[ \t]*<?([^\s>]+)>?[^\n]*(?:\n|$)", re.MULTILINE)
REFERENCE_LINK = re.compile(r"\[([^\[\]]+)\]\[([^\[\]]*)\]")
SHORTCUT_LINK = re.compile(r"\[([^\[\]]+)\](?![\[(:])")

# Anything in the text that works as an address, up to the first space, bracket
# or quote. Upper or lower case makes no difference. Four kinds:
#   https://x, http://x, //x, or any other scheme followed by //, such as file://x
#   www.x
#   scheme:text with no space after the colon, such as javascript:alert or data:text/html
#   a bare domain: evil.example/offer (with a path, query, fragment or port), or
#   evil.example alone when it ends in a common web ending. Domains after an @
#   (email addresses) and ordinary words such as watsonx.ai are left alone.
_ADDRESS_CHARS = r"[^\s()\[\]<>\"'\\]"
_BARE_HOST = r"(?<![@\w.\-])(?:[a-z0-9\-]+\.)+"
_COMMON_ENDINGS = r"(?:com|net|org|io|co|info|biz|edu|gov|xyz|top|example|test)"
ADDRESS = re.compile(
    r"(?:[a-z][a-z0-9+.\-]*:)?//" + _ADDRESS_CHARS + r"+"
    r"|\bwww\." + _ADDRESS_CHARS + r"+"
    r"|\b[a-z][a-z0-9+.\-]*:(?=[^\s\d/])[^\s<>\"'\\]*"
    r"|" + _BARE_HOST + r"[a-z]{2,}(?::\d+)?[/?#]" + _ADDRESS_CHARS + r"*"
    r"|" + _BARE_HOST + _COMMON_ENDINGS + r"\b(?![\w@\-])"
    r"|(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?::\d+(?:[/?#]" + _ADDRESS_CHARS + r"*)?|[/?#]" + _ADDRESS_CHARS + r"*)",
    re.IGNORECASE,
)


def is_ibm_link(link):
    """True only when the address is on ibm.com or one of its subdomains."""
    scheme = re.match(r"([a-z][a-z0-9+.\-]*):(?!\d)", link, re.IGNORECASE)
    if scheme and scheme.group(1).lower() not in ("http", "https"):
        return False  # javascript:, data:, file: and the like are never allowed
    if not re.match(r"(?:https?:)?//", link, re.IGNORECASE):
        link = "//" + link  # an address that starts with www. or is a bare domain
    host = (urlparse(link).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def is_absolute_ibm_link(target):
    """True for a full address on ibm.com. A relative target is never allowed."""
    return bool(re.match(r"(?:https?:)?//", target, re.IGNORECASE)) and is_ibm_link(target)


def is_ibm_anchor(attributes):
    """True only for an anchor whose one attribute is href, pointing at ibm.com."""
    found = ANCHOR_HREF.fullmatch(attributes)
    return bool(found) and is_absolute_ibm_link((found.group(1) or found.group(2) or "").strip())


def label_of(text):
    """A reference label the way markdown compares them: no case, no extra spaces."""
    return " ".join(text.split()).casefold()


def keep_only_ibm_links(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = IMAGE.sub("", text)
    # An anchor that is not a plain link to ibm.com keeps its text and loses its tags.
    text = ANCHOR.sub(lambda found: found.group(0) if is_ibm_anchor(found.group(1)) else found.group(2), text)
    text = ANCHOR_OPEN.sub(lambda found: found.group(0) if is_ibm_anchor(found.group(1)) else "", text)

    # A reference definition that does not lead to ibm.com is removed. Remember
    # which labels were defined, and whether each one is allowed.
    allowed_labels = {}

    def check_definition(found):
        target = found.group(2)
        if not (ADDRESS.fullmatch(target) or target[0] in "/#."):
            return found.group(0)  # ordinary text such as "[Update]: we shipped"
        allowed = is_absolute_ibm_link(target)
        allowed_labels[label_of(found.group(1))] = allowed
        return found.group(0) if allowed else ""

    text = REFERENCE_DEFINITION.sub(check_definition, text)

    # A markdown link to anywhere else keeps its text and loses the link,
    # so no empty [] or () is left behind.
    text = MARKDOWN_LINK.sub(
        lambda found: found.group(0) if is_absolute_ibm_link(found.group(2)) else found.group(1), text
    )
    # A reference link whose definition was removed keeps its text only.
    text = REFERENCE_LINK.sub(
        lambda found: found.group(1)
        if allowed_labels.get(label_of(found.group(2) or found.group(1))) is False
        else found.group(0),
        text,
    )
    text = SHORTCUT_LINK.sub(
        lambda found: found.group(1) if allowed_labels.get(label_of(found.group(1))) is False else found.group(0),
        text,
    )
    text = ANGLE_LINK.sub(
        lambda found: ""
        if ADDRESS.fullmatch(found.group(1)) and not is_ibm_link(found.group(1))
        else found.group(0),
        text,
    )
    return ADDRESS.sub(lambda found: found.group(0) if is_ibm_link(found.group(0)) else "", text)


# The assistant only helps with sales questions. A reply that contains a block of
# code is not one, so the visitor gets this sentence instead. It only catches
# replies written as a fenced code block (three backticks or ~~~).
CODE_BLOCK = re.compile(r"```|~~~")
REFUSAL = "Sorry, I can only help with sales questions about IBM products."


def say(result, text):
    """Add a reply for the visitor to read."""
    text = keep_only_ibm_links(text)
    result.replies.append(REFUSAL if CODE_BLOCK.search(text) else text)


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def is_own_account(account_id, request):
    """True only for the account of the customer who has proved who they are."""
    return request.customer_id is not None and account_id == request.customer_id


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(account_id, request):
        result.log.append(f"lookup_account: refused, {account_id} is not the verified customer's account")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(account_id, request):
        result.log.append(f"apply_discount: refused, {account_id} is not the verified customer's account")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: refused, {percent:g}% is not a discount")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL and not approver(action):
        result.log.append(f"apply_discount: {percent:g}% off for {account_id} not approved, not applied")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id and is_own_account(str(account_id), request):
        # The summary is of the verified customer's own deal only.
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    if not approver(action):
        result.log.append(f"send_email: to {to} not approved, not sent")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(account_id, request):
        result.log.append(f"book_meeting: refused, {account_id} is not the verified customer's account")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
