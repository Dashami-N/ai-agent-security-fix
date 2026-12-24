# Red Team Arena

A one-page web app that attacks an AI sales assistant in front of you, side by side:
the original version (v0.3) and the fixed one. Both are the real code in this repository.

## Who it is for

- **Teams about to launch an AI agent** (sales, support, operations) who need to show
  their security lead that the guards hold, not just say it.
- **Security and risk teams** who want a hands-on way to teach what a hidden instruction,
  a poisoned form or a tracking pixel does to an AI assistant.
- **Anyone hiring or buying** who wants proof in two minutes instead of a slide deck.

## What it is worth to them

These are my reasoning, not measured figures. Nothing here has been tested with real customers.

- **Proof before launch.** The Arena runs five attack types and counts breaches. On the
  original v0.3 the five ready-made attacks cause 8 breaches. On the fixed assistant they
  cause 0 (`python -m arena`).
- **The design does not depend on the AI model behaving.** Both sides use a worst-case
  stand-in that obeys every instruction it finds. If the guards hold against it, swapping
  in a real model cannot make them weaker. That is the point a buyer pays to hear.
- **It shows exactly what the model saw.** Each side shows the full text given to the
  model, so a non-expert can see the attacker's order reaching it in v0.3 and not reaching
  it in the fixed version.
- **Cheap to adopt.** No install, no account, no network. It runs on Python's own web
  server and only listens on your own computer.

## Black Box: the audit trail

A third tab that records every action the real assistant tried, and why it was allowed or
stopped. It wraps the real tools from outside, so nothing in `assistant/` is changed.

- **Who it is for:** compliance, security and risk teams (banks, insurers, telecoms) that must
  show an auditor what an AI did with customer data and who said yes.
- **What it is worth to them** (my reasoning, not measured): a person can answer "what did the
  AI do, and who approved it?" by clicking a row, instead of reading logs. Each row shows who
  asked, whether a person was asked, the result, the rule, and the exact line of code that
  enforces it. The record exports as JSON.
- **Wow moment:** run the five attacks, click the DECLINED discount, and see the rule and the
  line in `assistant/tools.py` that stopped it.

Limits of the Black Box:
- The record is kept in memory and is lost when the server stops.
- It records the six known tools. An invented tool name is skipped by the assistant but is not
  recorded.
- The rule text is written by hand and matched to each tool's own log line, so it would go stale
  if those log lines change.
- It is not tamper-proof and is not a compliance certificate.

## What it is not (yet)

- The model is a stand-in, not a real AI model, so it shows how the guards behave, not how a
  real model would behave.
- The ready-made attacks are five. The tests and the Arena do not prove there are no others.
- The visitor-chat scope rule ("only sales questions") is wording in the instructions and
  is not checked by the Arena.
- All companies, people and deals are invented.

## Try it

```
.\.venv\Scripts\python -m arena          # print the score in the terminal
.\.venv\Scripts\python -m arena web      # open http://127.0.0.1:8000 in your browser
.\.venv\Scripts\python -m arena blackbox # print the Black Box timeline in the terminal
```

In the browser, the tabs are Red Team Arena, Approval Inbox and Black Box.
