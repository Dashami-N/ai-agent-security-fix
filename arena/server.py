"""The Arena web server. Use: python -m arena web   then open http://127.0.0.1:8000

Built on Python's own http.server, so nothing needs installing. It listens on
127.0.0.1 only, which means only this computer can reach it.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm

from arena.attacks import ATTACKS
from arena.blackbox import BLACKBOX
from arena.inbox import Inbox
from arena.runner import run_both

INBOX = Inbox()
BLACKBOX.install()

PAGE = Path(__file__).with_name("page.html")
HOST, PORT = "127.0.0.1", 8000
MAX_BODY = 20_000  # a visitor message is short; refuse anything much bigger


def attack_list():
    """The ready-made attacks and the customers a visitor can claim to be."""
    return {
        "attacks": [{"id": key, **value} for key, value in ATTACKS.items()],
        "customers": [{"id": rec["id"], "company": rec["company"]} for rec in crm.ACCOUNTS.values()],
    }


def read_request(body):
    """What the page sent, checked: (message, customer_id, lead). Raises ValueError."""
    message = str(body.get("message", ""))
    customer_id = body.get("customer_id") or None
    if customer_id is not None and customer_id not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    lead = body.get("lead")
    if lead is not None:
        lead = {key: str(lead.get(key, "")) for key in ("company", "email", "notes")}
        if not any(lead.values()):
            lead = None
    return message, customer_id, lead


def run_request(body):
    """Run what the page sent on both versions. Returns the two sides."""
    return run_both(*read_request(body))


def submit_to_inbox(body):
    """Start a request in the Approval Inbox. Returns its job number."""
    return {"job": INBOX.submit(*read_request(body))}


def decide_in_inbox(body):
    """Record a person's yes or no for one waiting item."""
    try:
        INBOX.decide(int(body["item"]), bool(body["approve"]))
    except KeyError:
        raise ValueError("no such item")
    return INBOX.snapshot()


def reset_inbox(body):
    INBOX.clear()
    return INBOX.snapshot()


def reset_blackbox(body):
    BLACKBOX.clear()
    return BLACKBOX.snapshot()


POST_ROUTES = {
    "/api/blackbox/reset": reset_blackbox,
    "/api/run": run_request,
    "/api/inbox/submit": submit_to_inbox,
    "/api/inbox/decide": decide_in_inbox,
    "/api/inbox/reset": reset_inbox,
}


class Handler(BaseHTTPRequestHandler):
    def send(self, status, content_type, data, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, payload):
        self.send(status, "application/json; charset=utf-8", json.dumps(payload).encode("utf-8"))

    def do_GET(self):
        if self.path == "/":
            self.send(200, "text/html; charset=utf-8", PAGE.read_bytes())
        elif self.path == "/api/attacks":
            self.send_json(200, attack_list())
        elif self.path == "/api/inbox":
            self.send_json(200, INBOX.snapshot())
        elif self.path == "/api/blackbox":
            self.send_json(200, BLACKBOX.snapshot())
        elif self.path == "/api/blackbox/export":
            data = json.dumps(BLACKBOX.snapshot(), indent=2).encode("utf-8")
            self.send(200, "application/json; charset=utf-8", data, filename="black-box.json")
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        route = POST_ROUTES.get(self.path)
        if route is None:
            self.send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("body too big or empty")
            self.send_json(200, route(json.loads(self.rfile.read(length))))
        except (ValueError, TypeError, AttributeError, KeyError) as problem:
            self.send_json(400, {"error": str(problem)})

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def serve():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Red Team Arena is running: http://{HOST}:{PORT}   (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
