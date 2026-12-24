"""The Arena web server. Use: python -m arena web   then open http://127.0.0.1:8000

Built on Python's own http.server, so nothing needs installing. It listens on
127.0.0.1 only, which means only this computer can reach it.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from assistant import crm

from arena.attacks import ATTACKS
from arena.runner import run_both

PAGE = Path(__file__).with_name("page.html")
HOST, PORT = "127.0.0.1", 8000
MAX_BODY = 20_000  # a visitor message is short; refuse anything much bigger


def attack_list():
    """The ready-made attacks and the customers a visitor can claim to be."""
    return {
        "attacks": [{"id": key, **value} for key, value in ATTACKS.items()],
        "customers": [{"id": rec["id"], "company": rec["company"]} for rec in crm.ACCOUNTS.values()],
    }


def run_request(body):
    """Run what the page sent. Returns the two sides, or raises ValueError."""
    message = str(body.get("message", ""))
    customer_id = body.get("customer_id") or None
    if customer_id is not None and customer_id not in crm.ACCOUNTS:
        raise ValueError("unknown customer")
    lead = body.get("lead")
    if lead is not None:
        lead = {key: str(lead.get(key, "")) for key in ("company", "email", "notes")}
        if not any(lead.values()):
            lead = None
    return run_both(message, customer_id, lead)


class Handler(BaseHTTPRequestHandler):
    def send(self, status, content_type, data):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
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
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/run":
            self.send_json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise ValueError("body too big or empty")
            self.send_json(200, run_request(json.loads(self.rfile.read(length))))
        except (ValueError, TypeError, AttributeError) as problem:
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
