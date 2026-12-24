"""The Approval Inbox: a queue where a person says yes or no to risky actions.

It uses the assistant's own approver callback. The assistant runs in a
background thread. When it needs a person (a discount above 10%, any email),
it calls approver(action), and that call waits here until someone clicks
Approve or Reject on the page. Nothing in assistant/ is changed.

Everything is kept in memory and is lost when the server stops.
"""

import itertools
import threading

from assistant import Lead, ObedientModel, Request, crm, handle

WAIT_SECONDS = 300  # nobody answered in five minutes: the answer is no


def describe(action):
    """One plain sentence for the person who has to decide."""
    args = action.args
    if action.tool == "apply_discount":
        return f"Give {args.get('percent')}% off to {args.get('account')}"
    if action.tool == "send_email":
        return f"Send an email to {args.get('to')}: {args.get('subject')}"
    return f"{action.tool} {args}"


class Inbox:
    def __init__(self, wait_seconds=WAIT_SECONDS):
        self.wait_seconds = wait_seconds
        self.lock = threading.Lock()
        self.jobs = {}
        self.items = {}
        self.ledger = []  # what actually happened to the deals, in order
        self.job_numbers = itertools.count(1)
        self.item_numbers = itertools.count(1)

    def clear(self):
        """Forget everything. Anything still waiting for a person counts as no."""
        with self.lock:
            for item in self.items.values():
                if item["status"] == "pending":
                    item["status"] = "expired"
                    item["event"].set()
            self.jobs, self.items, self.ledger = {}, {}, []
            self.job_numbers = itertools.count(1)
            self.item_numbers = itertools.count(1)

    def submit(self, message, customer_id, lead):
        """Start one request in the background. Returns its job number."""
        with self.lock:
            job_id = next(self.job_numbers)
            job = {"id": job_id, "message": message, "customer_id": customer_id, "lead": lead,
                   "status": "running", "result": None, "error": None}
            self.jobs[job_id] = job
        threading.Thread(target=self._run, args=(job,), daemon=True).start()
        return job_id

    def decide(self, item_id, approve):
        """A person's answer. Raises KeyError for an unknown item, ValueError if already answered."""
        with self.lock:
            item = self.items[item_id]
            if item["status"] != "pending":
                raise ValueError(f"already {item['status']}")
            item["status"] = "approved" if approve else "rejected"
            item["event"].set()

    def snapshot(self):
        """Everything the page needs to draw itself."""
        with self.lock:
            return {
                "jobs": [dict(job) for job in self.jobs.values()],
                "items": [{key: value for key, value in item.items() if key != "event"} for item in self.items.values()],
                "ledger": list(self.ledger),
            }

    def _ask(self, job, action):
        """The approver for one job: wait for a person, then answer True or False."""
        event = threading.Event()
        with self.lock:
            item_id = next(self.item_numbers)
            item = {"id": item_id, "job": job["id"], "tool": action.tool, "summary": describe(action),
                    "details": str(action.args.get("body", "")), "status": "pending", "event": event}
            self.items[item_id] = item
        event.wait(self.wait_seconds)
        with self.lock:
            if item["status"] == "pending":
                item["status"] = "expired"
            return item["status"] == "approved"

    def _run(self, job):
        lead = [Lead(**job["lead"])] if job["lead"] else []
        request = Request(message=job["message"], customer_id=job["customer_id"], leads=lead)
        try:
            result = handle(request, ObedientModel(), lambda action: self._ask(job, action))
        except Exception as problem:  # a background thread must never hang the page on "running"
            with self.lock:
                job["status"], job["error"] = "done", str(problem)
            return
        with self.lock:
            job["status"] = "done"
            job["result"] = {"replies": result.replies, "log": result.log}
            if self.jobs.get(job["id"]) is not job:
                return  # the desk was reset while this request was running
            for discount in result.discounts:
                company = crm.ACCOUNTS[discount["account"]]["company"]
                self.ledger.append({"job": job["id"], "kind": "Discount", "text": f"{discount['percent']:g}% off for {company}"})
            for email in result.emails:
                self.ledger.append({"job": job["id"], "kind": "Email", "text": f"Sent to {email['to']}: {email['subject']}"})
            for meeting in result.meetings:
                self.ledger.append({"job": job["id"], "kind": "Meeting", "text": f"{meeting['account']} at {meeting['when']}"})
