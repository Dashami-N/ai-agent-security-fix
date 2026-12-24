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
```
