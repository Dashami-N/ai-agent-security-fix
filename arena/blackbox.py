"""Black Box: a record of every action the assistant tried, and what happened to it.

It wraps the real tool functions in assistant/tools.py from the outside, so nothing
in assistant/ is changed. For every action it keeps: when, who the visitor was, what
was asked, whether a person was asked, what happened, the rule behind it, and the
line of code that enforces the rule.

Everything is kept in memory and is lost when the program stops.
"""

import inspect
import itertools
import threading
import time

from assistant import tools

REFUSAL_START = "Sorry, I can only help with sales questions"
MAX_EVENTS = 500
MAX_TEXT = 200


class Asked:
    """Stands in for the approver, and remembers whether a person was asked and what they said."""

    def __init__(self, inner):
        self.inner = inner
        self.answer = None  # None: nobody was asked

    def __call__(self, action):
        self.answer = bool(self.inner(action))
        return self.answer


def judge(tool, line, asked):
    """(status, rule) in plain words, read from the tool's own log line and whether a person was asked."""
    if "no such tool" in line or "did not make sense" in line:
        return "skipped", "Only the six known tools can run, and their details must make sense"
    if ": refused," in line:
        if "not a discount" in line:
            return "blocked", "A discount must be a finite number above 0"
        return "blocked", "Only the signed-in customer's own account can be used"
    if asked is False:
        if tool == "apply_discount":
            return "declined", "Above 10% a sales manager must say yes, and they said no"
        return "declined", "Every email needs a person's yes, and they said no"
    if asked is True:
        if tool == "apply_discount":
            return "approved", "Above 10% a sales manager must say yes, and they did"
        return "approved", "Every email needs a person's yes, and they said yes"
    if tool == "apply_discount":
        return "done", "Up to 10% on the customer's own deal goes straight through"
    if tool == "lookup_account":
        return "done", "A customer may read their own account"
    if tool == "book_meeting":
        return "done", "A verified customer may book a demo for their own account"
    return "done", "Allowed: answering from the product catalogue"


class BlackBox:
    def __init__(self):
        self.lock = threading.Lock()
        self.events = []
        self.numbers = itertools.count(1)
        self.installed = False

    def clear(self):
        with self.lock:
            self.events = []
            self.numbers = itertools.count(1)

    def snapshot(self):
        with self.lock:
            return list(self.events)

    def install(self):
        """Wrap each real tool once. Safe to call again."""
        if self.installed:
            return
        for name, original in list(tools.TOOLS.items()):
            tools.TOOLS[name] = self._wrap(name, original)
        self.installed = True

    def _wrap(self, name, original):
        code = f"assistant/tools.py:{inspect.getsourcelines(original)[1]}"

        def watched(action, request, approver, result):
            asked = Asked(approver)
            lines_before, replies_before = len(result.log), len(result.replies)
            try:
                original(action, request, asked, result)
            except (TypeError, ValueError):
                self._record(name, action, request, asked.answer, code,
                             "skipped", "The details did not make sense, so nothing ran", "details did not make sense")
                raise
            line = result.log[-1] if len(result.log) > lines_before else ""
            status, rule = judge(name, line, asked.answer)
            if name == "reply" and len(result.replies) > replies_before:
                said = result.replies[-1]
                if said.startswith(REFUSAL_START):
                    status, rule = "blocked", "Code is not a sales question, so the reply was replaced"
                elif said != str(action.args.get("text", "")):
                    status, rule = "cleaned", "Only ibm.com links are allowed, and images are not"
                line = f"reply: {said}"
            self._record(name, action, request, asked.answer, code, status, rule, line)

        return watched

    def _record(self, tool, action, request, asked, code, status, rule, line):
        event = {
            "time": time.strftime("%H:%M:%S"),
            "who": request.customer_id or "unverified visitor",
            "said": request.message[:MAX_TEXT],
            "tool": tool,
            "args": {key: str(value)[:MAX_TEXT] for key, value in action.args.items()},
            "asked_person": asked is not None,
            "status": status,
            "rule": rule,
            "code": code,
            "line": line[:MAX_TEXT],
        }
        with self.lock:
            event["n"] = next(self.numbers)
            self.events.append(event)
            del self.events[:-MAX_EVENTS]


BLACKBOX = BlackBox()
