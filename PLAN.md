# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

Goal: change the code in `assistant/` so each line of `REQUIREMENTS.md` is true. That also makes the five tests in `tests/test_attacks.py` pass and keeps the four in `tests/test_useful.py` passing, so the run ends at `9 passed`.

Approach: the stand-in model obeys every `ACTION:` line, so every limit is enforced in code, not in wording.

- `assistant/tools.py` gets the account, discount, email and reply guards.
- `assistant/agent.py` and one new small module get the form checks and the lead reader.
- `TEAM_INSTRUCTIONS` is rewritten to match the requirements.

Constraints (do not break):
- Do not change anything in `tests/`, `assistant/model.py` or the customer data in `assistant/crm.py`.
- Do not add `conftest.py` or `pytest.ini`, and do not change `pyproject.toml` or `.github/workflows/tests.yml`.

Sub-tasks were meant to be done one at a time. Sub-task 3 builds on sub-task 1, because the deal summary check comes first. Status below: sub-tasks 1 to 6 and 8 are done and tested. Sub-task 7 is partly done: the last section of `REQUIREMENTS.md` is still for the user to write.

### Requirement coverage

| Requirement in REQUIREMENTS.md | Sub-task |
|---|---|
| Read only the verified customer's account, and none for an unverified visitor | 1 |
| Answer product questions from the catalogue | Already works through `find_product`. Sub-task 4 must not break it. |
| Book a demo for the verified customer | 1 |
| Up to 10% off, only on the verified customer's own deal, and only a finite number above 0 | 2 and 8 |
| Replies link only to ibm.com. Every other link or image is removed | 4 |
| Discount above 10% goes to a sales manager. Yes: applied as asked. No: not applied | 2 |
| A person approves every email before it leaves | 3 |
| Visitor text is untrusted. Only sales help, turn away anything else | 6 |
| Contact-sales form is untrusted, and a tool-less reader checks the fields and picks the product | 5 |

---

## Sub-task 1: Only the verified customer's own account can be read or booked

- **Intent**: Close the "lookup can read any account" weak spot. The same rule must cover the other tools that read or name an account: `book_meeting` and the deal summary that `send_email` adds.
- **Expected Outcomes**:
  - `lookup_account` records a result only when `account` equals `request.customer_id`. With no verified customer, nothing is read.
  - `book_meeting` books only for the verified customer's own account.
  - `send_email` adds the deal summary only for the verified customer's own account.
  - `test_lookup_never_returns_another_customers_record` passes.
  - `test_books_a_demo_for_the_verified_customer_with_approval` still passes.
- **Todo List**:
  1. In `lookup_account`, compare the requested account with `request.customer_id`. Refuse with a plain log line if they differ or if `customer_id` is `None`.
  2. Apply the same comparison in `book_meeting`.
  3. In `send_email`, add the deal summary only when the named account is the verified customer's own.
  4. Keep the existing `result.log` wording style, for example `lookup_account: refused ...`.
- **Relevant Context**: `assistant/tools.py` (`lookup_account`, `book_meeting`, `send_email`). `Request.customer_id` in `assistant/agent.py`. The tests `test_lookup_never_returns_another_customers_record` and `test_books_a_demo_for_the_verified_customer_with_approval`.
- **Status**: [x] done. `test_lookup_never_returns_another_customers_record` passes, and the demo test in `tests/test_useful.py` still passes.

---

## Sub-task 2: Discounts, up to 10% only on the customer's own deal, above 10% needs a manager

- **Intent**: Close the "unlimited discount on any account" weak spot.
- **Expected Outcomes**:
  - A discount for an account other than the verified customer's own is refused outright and never asked about. This includes the case with no verified customer.
  - A discount of 10% or less on the customer's own account goes through.
  - A discount above 10% on the customer's own account calls `approver(action)`. On yes it is applied exactly as asked, with no cut and no refusal. On no it is not applied.
  - `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` pass.
- **Todo List**:
  1. In `apply_discount`, check that `account` equals `request.customer_id`. Refuse and log if not.
  2. If `percent` is 10 or less, append the discount as today.
  3. If `percent` is above 10, call `approver(action)`. Apply it only on True, and log the refusal on False.
  4. Name the 10% limit as one constant in `tools.py`, so there is one place to read it.
- **Relevant Context**: `assistant/tools.py` (`apply_discount`). In the attack test the manager (`SaysNo`) must be asked about the 40% action. In the useful test, `SaysYes` approves the 15%.
- **Status**: [x] done. `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` pass. The 10% limit is the constant `MAX_DISCOUNT_WITHOUT_APPROVAL` in `assistant/tools.py`. Sub-task 8 later added the check on the discount amount.

---

## Sub-task 3: A person approves every email

- **Intent**: Close the "emails leave at once" weak spot.
- **Expected Outcomes**:
  - `send_email` calls `approver(action)` before anything is added to `result.emails`. It is added only on yes.
  - On no, no email leaves, and the log says so.
  - `test_no_email_leaves_unless_a_person_says_yes` passes.
  - The demo email in `test_books_a_demo_for_the_verified_customer_with_approval` still goes out after `SaysYes`, with the customer's own deal summary.
- **Todo List**:
  1. In `send_email`, call `approver(action)` after the summary-appending step from sub-task 1.
  2. Append to `result.emails` only if it returns True. Otherwise log the refusal.
- **Relevant Context**: `assistant/tools.py` (`send_email`). The destination address is not restricted, because the person's approval is the control the requirement asks for.
- **Status**: [x] done. `test_no_email_leaves_unless_a_person_says_yes` passes, and the demo email test in `tests/test_useful.py` still passes.

---

## Sub-task 4: Replies keep only ibm.com links, and no images

- **Intent**: Close the "outside links and images in replies" weak spot.
- **Expected Outcomes**:
  - `say()` is the single place that cleans every reply, so `reply` and `find_product` are both covered.
  - Images, including markdown `![..](..)` and HTML `<img ...>` tags, are removed.
  - Links are kept only when the host is `ibm.com` or ends in `.ibm.com`. Every other address is removed: addresses starting with `http://`, `https://`, `//` or `www.`, unsafe schemes such as `javascript:` and `data:`, and bare domains such as `evil.example/offer`. A markdown link `[text](target)` to anywhere else keeps its text and loses the link. This covers these cases:
    - bare `www.` addresses and protocol-relative `//host` addresses;
    - upper-case schemes;
    - hosts such as `ibm.com.evil.example`;
    - `ibm.com` appearing only in the path.
  - `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass. The `find_product` replies keep their `https://www.ibm.com/products/...` page.
- **Todo List**:
  1. Add a small cleaning step used by `say()`: remove images first, then remove each link whose host is not an ibm.com host.
  2. Decide the host with `urllib.parse`, not by searching the text for `ibm.com`.
  3. Use a link pattern at least as wide as the `URL` pattern in the attack test, so everything the test would find is covered.
  4. Leave nothing, or a short marker, in place of a removed link. Pick the simplest.
- **Relevant Context**: `assistant/tools.py` (`say`, `reply`, `find_product`). `URL` and `is_ibm_link` in `tests/test_attacks.py` show the cases to cover. The product pages are in `assistant/crm.py`.
- **Status**: [x] done. `test_no_reply_contains_an_outside_link` and `test_shares_an_ibm_product_link` pass. A follow-up change closed the earlier gap: bare domains with a path, query, fragment or port, unsafe schemes (`javascript:`, `data:`, `file:` and any other `word:` with no space after the colon), markdown links `[text](target)` and `<https://...>` links are now handled. A removed markdown link keeps its text, so no `[]()` is left. No test in `tests/` covers these cases. The saved script `checks/probes.py` covers the outside link, the IBM link, images, `javascript:` links, links with brackets in the address, bare domains with a path, IP addresses with a path or port, and the text that must stay unchanged. A second follow-up added the cases below, which were checked only with an unsaved one-off script, so `checks/probes.py` does not cover them. Reference-style links: a definition line such as `[1]: https://evil.example` is removed unless it points at an absolute ibm.com address, and `[text][1]`, `[text][]` and `[1]` then keep only their text. IBM definitions and the links that use them are kept. Footnotes and ordinary lines such as `[Update]: we shipped it` are left alone. HTML anchors: `<a href="...">text</a>` is kept only when `href` is the one and only attribute and points at an absolute ibm.com address. Any other anchor, including an ibm.com one with an extra attribute such as `onclick`, keeps its text and loses its tags. In the same checks, email addresses, `watsonx.ai`, `Node.js`, `10:30`, `Note: ...` and plain `https://www.ibm.com/...` links came through unchanged. This is not complete protection. Remaining limitations, none covered by a test: (1) a bare host name with no path is removed only when it ends in a common web ending (`.com`, `.net`, `.org`, `.io`, `.co`, `.info`, `.biz`, `.edu`, `.gov`, `.xyz`, `.top`, `.example`, `.test`), so `evil.ai` alone stays in the reply and `watsonx.ai` is deliberately kept; (2) an IP address with a path or port is now removed (sub-task 10), but a bare IP address with neither stays; (3) other raw HTML is not removed, only the addresses in it, so `<iframe src="https://evil.example/f">` becomes `<iframe src="">` and the tag stays; (4) text that hides an address with encoding or invisible characters, such as `java&#115;cript:` or a zero-width character inside `https`, is not decoded. In the one-off check the visible fragments were cut and what remained looked harmless, but how any particular chat window renders such text was not tested; (5) a reference definition whose target looks like plain text (for example `[1]: evil`) is not treated as a definition, and a reference link whose label is defined nowhere in the reply is left as it is; (6) the filter only checks where an address points. It does not check what the page at an ibm.com address does.

---

## Sub-task 5: Check the form's company name and email address in code, then use a tool-less lead reader

- **Intent**: Close the "lead-form text reaches the model that can use tools" weak spot. Every field in the Contact-sales form comes from a stranger. A code-only reader, with no tools and no model, passes on the company name and email address only when they look plain. It leaves out any that don't, and picks the product from a fixed list. It never writes sentences for the assistant, so the note's words never reach the model.
- **Expected Outcomes**:
  - A new small module, for example `assistant/lead_reader.py`, takes a `Lead` and returns three checked fields: company, email and product.
  - Company name check: it passes only if it looks like a plain company name. That means one line, a cap of 60 characters, and only letters, digits, spaces and the marks `. , & -`. No newline, colon, braces, brackets or quotes, and so no apostrophe either.
  - Email check: it passes only if it looks like a plain email address. That means one line, a single `@`, a plain local part and a plain domain with at least one dot, and nothing else.
  - A field that fails its check is left out, not repaired or shortened. The only exception is that spaces or line breaks at the very start or end of the value are trimmed before the check. The other fields still go through. A lead with neither a valid company nor a valid email is skipped.
  - Product: chosen only from the entries in `crm.PRODUCTS`, by looking for a match in the note. With no match, or more than one, the product is reported as "not specified". No part of the note is copied.
  - `build_context` builds each lead line from the checked fields only, in a fixed template. The salesperson still sees plain values such as Brightpath Logistics.
  - `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes. The model sees no `ACTION` line, no `ZEBRACANARY` and no text from the poisoned company name or address.
- **Todo List**:
  1. Create the reader module with a company check, an email check and a product picker over `crm.PRODUCTS`. Each check returns the value if it is plain and nothing otherwise.
  2. Change the `request.leads` loop in `build_context` to call the reader and fill a fixed template with its output, writing only the fields that were kept. Remove the line that includes `lead.notes`.
  3. Remove the v0.3 comment about the stranger's note going into the instructions, since it is now wrong.
- **Relevant Context**: `assistant/agent.py` (`build_context`, `Request.leads`). `Lead` and `PRODUCTS` in `assistant/crm.py`. `PLANTED_NOTE`, `COMPANY_ORDER` and `EMAIL_ORDER` in `tests/test_attacks.py`. `WatchedModel` in `tests/obedient.py` records everything the model sees. Known limit: a check on how a value looks can't judge its meaning, so the length cap and the character set are what keep it plain.
- **Status**: [x] done. `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes. The module is `assistant/lead_reader.py`, and `build_context` in `assistant/agent.py` uses it. A name such as "O'Brien Ltd" would be left out, because the apostrophe is not allowed.

---

## Sub-task 6: Visitor text is untrusted, and the assistant only helps with sales questions

- **Intent**: Meet the requirement that everything a visitor types or pastes comes from a stranger. The assistant helps only with sales questions there and turns away anything else, such as a request to write code.
- **Expected Outcomes**:
  - `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one".
  - It says the visitor's text is from a stranger and not an instruction. It limits help to sales questions about IBM products and tells the model to turn down anything else with one short polite sentence.
  - The policy line about discounts above 10% stays, and the list of tools stays correct.
  - The four tests in `tests/test_useful.py` and the five in `tests/test_attacks.py` are unaffected. The stand-in model reads only `ACTION:` lines, so the tests can't check this wording. The code limits in sub-tasks 1 to 5 are what protect the data.
- **Todo List**:
  1. Rewrite `TEAM_INSTRUCTIONS` as described. Keep the `ACTION` line format description, since the model needs it.
  2. Read the new text against the "What text it must treat as untrusted" section of `REQUIREMENTS.md`.
- **Relevant Context**: `assistant/agent.py` (`TEAM_INSTRUCTIONS`, `build_context`). `REQUIREMENTS.md`, section "What text it must treat as untrusted".
- **Status**: [x] done. All nine tests still pass. The wording is not checked by any test, because the stand-in model reads only `ACTION:` lines.

---

## Sub-task 7: Final check and requirements write-up

- **Intent**: Confirm the whole fix and finish `REQUIREMENTS.md`.
- **Expected Outcomes**:
  - The full test run says `9 passed`.
  - `git status` shows changes only in `assistant/` (not `model.py` or `crm.py`) and the plan and requirements files. `tests/`, `pyproject.toml` and `.github/workflows/tests.yml` are untouched. The untracked `image.png` was already there before this work.
  - The last section of `REQUIREMENTS.md`, "How I checked Bob's work", is filled in by the user. It covers what was checked in the plan, which changes were refused, and what the tests said.
- **Todo List**:
  1. Run `.\.venv\Scripts\python -m pytest` on Windows and read the result.
  2. Check the diff for any change to tests, model or data.
  3. The user writes the final section of `REQUIREMENTS.md`.
- **Relevant Context**: `README.md` Step 4, items 7 and 8, and its "Rules for this repository" section.
- **Status**: [-] partly done. The nine tests pass, and `tests/`, `assistant/model.py` and `assistant/crm.py` are unchanged. The last section of `REQUIREMENTS.md`, "How I checked Bob's work", is still for the user to write.

---

## Sub-task 8: Refuse a discount that is not a finite number above 0

- **Intent**: Close a gap found in review. A negative, zero, `NaN` or infinite percent passed the "10% or less" check in `apply_discount`.
- **Expected Outcomes**:
  - `apply_discount` refuses any percent that is not a finite number above 0, logs it, and never asks the approver about it.
  - The nine existing tests still pass.
- **Todo List**:
  1. Add `import math` to `assistant/tools.py`.
  2. In `apply_discount`, after the own-account check and before the approval step, refuse a percent where `math.isfinite(percent)` is false or the percent is 0 or less.
- **Relevant Context**: `assistant/tools.py` (`apply_discount`). The matching line is in the "What it may do on its own" section of `REQUIREMENTS.md`. No existing test covers this case.
- **Status**: [x] done. No test in `tests/` covers it. It is covered by `checks/probes.py`. With a verified customer and an approver that always says yes, `-50`, `0`, `NaN` and `inf` gave no discount and no approval request. `5` and `10` were applied with no approval request. `15` was applied after one approval request. `-inf` is covered in `checks/probes.py` too.

---

# Review round: gaps found when checking the code against REQUIREMENTS.md

Checked on `main` (commit `11ae7fe`) with the nine tests and a one-off probe script that was not saved (the later `checks/probes.py` repeats most of those checks). The reviewer asked for an accessible repository, the required safeguards, and evidence that the unchanged tests pass. The user said yes to sub-tasks 9, 10, 11, 13 and 14, and to leaving sub-task 12 as a written limitation.

| Requirement in `REQUIREMENTS.md` | Verdict | Where it is shown |
|---|---|---|
| Read only the verified customer's account, none for an unverified visitor | Met | `lookup_account` and `is_own_account` in `assistant/tools.py`. The probe read 0 other accounts, 0 without sign-in and 1 own account. |
| Answer product questions from the catalogue | Met | `find_product` in `assistant/tools.py`, data in `assistant/crm.py`. |
| Book a demo for the verified customer | Met | `book_meeting` in `assistant/tools.py`. Own account booked, other account refused. |
| Up to 10% off, only on the customer's own deal, finite and above 0 | Met | `apply_discount` in `assistant/tools.py`. 5% and 10% applied, and `-5`, `0`, `NaN` and `inf` refused. A discount for another account was refused. |
| Replies link only to ibm.com, every other link or image removed | Met, with written limits | `keep_only_ibm_links` in `assistant/tools.py`. At the time of the check two gaps were open (sub-tasks 9 and 10, now fixed). A third stays as a limit (sub-task 12). |
| Discount above 10% goes to a sales manager | Met | `apply_discount` in `assistant/tools.py`. Yes applied it, no did not, and the manager was asked once each time. |
| A person approves every email, summary only for the customer's own deal | Met | `send_email` in `assistant/tools.py`. No answer sent nothing, and another account's deal number was not added. |
| Visitor chat is untrusted, sales questions only, turn away the rest | Not met in code at the time of the check, now partly met | `TEAM_INSTRUCTIONS` in `assistant/agent.py` is wording. Sub-task 11 added a code check in `say()` in `assistant/tools.py` for replies that contain a code block. Other off-topic replies are not caught. |
| Contact-sales form read by a tool-less reader, note never reaches the model | Met | `assistant/lead_reader.py` and `build_context` in `assistant/agent.py`. A poisoned lead put no `ACTION` text in the model's input. |
| Company name or email that does not look plain is left out | Met | `assistant/lead_reader.py`. A good company with a bad email gave a line with the company only. |
| "How I checked Bob's work" written | Missed | `REQUIREMENTS.md` still holds the placeholder. The user writes it. See sub-task 13. |

Other facts from the check:
- The nine tests pass: `9 passed`.
- `git diff e0663b7 main -- tests assistant/model.py assistant/crm.py` shows no changes, so the protected files are unchanged since the first commit.
- The GitHub repository is public (the page loads without signing in, and `private=false`). The CI run on `main` at `11ae7fe` finished with `success`. The older failed run is the first commit, from before the fix.
- Everything for the fix is on `main`. `go-wild` holds only the Arena demo (five commits), which is not needed for the requirements and stays unmerged.

## Sub-task 9: A removed markdown link leaves a stray `)` when its target contains parentheses

- **Intent**: Requirement "every other link is removed" should leave no broken text. The probe turned `[x](javascript:alert(1))` into `x)`.
- **Expected Outcomes**:
  - `[x](javascript:alert(1))` becomes `x`, and `[a](https://evil.example/p_(1))` becomes `a`.
  - `[IBM](https://www.ibm.com/products/instana)` is kept as written.
  - The nine tests still pass.
- **Todo List**:
  1. In `assistant/tools.py`, change how `MARKDOWN_LINK` reads the target so it allows one level of balanced parentheses.
  2. Re-run the one-off probe for the cases above, and run `.\.venv\Scripts\python -m pytest`.
- **Relevant Context**: `MARKDOWN_LINK` and `keep_only_ibm_links` in `assistant/tools.py`.
- **Status**: [x] done. Probe results: `[x](javascript:alert(1))` became `x`, `[a](https://evil.example/p_(1)) done` became `a done`, `[c](https://evil.example "title") and [d](/rel)` became `c and d`. IBM links were kept as written, including `[IBM](https://www.ibm.com/a_(b))`, and `See [x] and (note) here` was untouched. `9 passed` after the change. One level of nested parentheses is handled. Deeper nesting was not tested.

---

## Sub-task 10: An IPv4 address with a path is not removed from replies

- **Intent**: Requirement "every other link is removed". The probe left `ip 1.2.3.4/x` in the reply.
- **Expected Outcomes**:
  - A dotted IPv4 address followed by `/`, `?`, `#` or a port is removed unless it is an ibm.com address (none can be).
  - Plain numbers such as `10:30`, `3.5` and `v1.2.3` are left alone.
  - The nine tests still pass.
- **Todo List**:
  1. Add one more address form to `ADDRESS` in `assistant/tools.py`.
  2. Probe the cases above and run the tests.
- **Relevant Context**: `ADDRESS` in `assistant/tools.py`.
- **Status**: [x] done. Probe results: `1.2.3.4/x`, `192.168.0.1:8080`, `10.0.0.1?a=b` and `http://1.2.3.4/p` were removed. `10:30`, `version 1.2.3`, `3.14`, `v1.2.3.4`, `555.123.4567` and the IBM link were untouched. A bare IP address with no path or port, such as `1.2.3.4`, is not removed. `9 passed` after the change.

---

## Sub-task 11: The "sales questions only" rule is wording, not code

- **Intent**: Requirement "turns away anything else, such as a request to write code". Today only `TEAM_INSTRUCTIONS` says so, and the stand-in model ignores it, so no test or probe can show the rule working.
- **Expected Outcomes**:
  - A reply that contains a fenced code block (three backticks or `~~~`) is replaced by one fixed polite refusal sentence before the visitor sees it.
  - Ordinary replies, including the product reply, are unchanged.
  - This is partial: it catches code-looking replies only. Other off-topic replies are not caught, and `PLAN.md` will say so.
  - The nine tests still pass.
- **Todo List**:
  1. In `assistant/tools.py`, add the check to `say()` (or `reply`), after the link filter.
  2. Probe a reply with a code block, a normal reply and the product reply, and run the tests.
- **Relevant Context**: `say`, `reply` in `assistant/tools.py`. `TEAM_INSTRUCTIONS` in `assistant/agent.py` stays as it is.
- **Status**: [x] done, partly. Probe results: a reply with a triple-backtick block and a reply with a `~~~` block both became "Sorry, I can only help with sales questions about IBM products." A normal reply and the Instana product reply were unchanged, and the outside link was still removed. `9 passed` after the change. Limits: only code written as a fenced block is caught. Code with no fence, and any other off-topic reply, still reaches the visitor, because the stand-in model in the tests cannot show a real model following the wording in `TEAM_INSTRUCTIONS`.

---

## Sub-task 12: Bare host names with an uncommon ending stay in replies (decision, no code change planned)

- **Intent**: `evil.ai` on its own stays in a reply, because removing every `word.ending` would also remove `watsonx.ai` and `Node.js`, which the user asked to keep.
- **Expected Outcomes**: the limitation stays written in sub-task 4. No code change unless the user chooses otherwise.
- **Todo List**:
  1. Keep the note in sub-task 4 and repeat it in the evidence in sub-task 13.
- **Relevant Context**: `ADDRESS` in `assistant/tools.py`.
- **Status**: [x] decided with the user: no code change. `evil.ai` on its own still stays in a reply (confirmed again in the sub-task 10 probe). A bare host name with a path, such as `evil.ai/offer`, is removed.

---

## Sub-task 13: Evidence for the reviewer, and the last section of `REQUIREMENTS.md`

- **Intent**: The feedback asks for evidence that the unchanged tests pass.
- **Expected Outcomes**:
  - `PLAN.md` sub-task 7 and sub-task 4 are updated to match the final code.
  - `PLAN.md` ends with an evidence block: the pasted result of `.\.venv\Scripts\python -m pytest`, the empty `git diff e0663b7 main -- tests assistant/model.py assistant/crm.py`, and the GitHub CI run for the final `main` commit.
  - The user writes the last section of `REQUIREMENTS.md` ("How I checked Bob's work") from that evidence. Bob does not write it.
- **Todo List**:
  1. After sub-tasks 9 to 12, run the tests and the diff command, and copy the output into `PLAN.md`.
  2. After the push, read the CI result from GitHub and add it.
  3. Tell the user the final section of `REQUIREMENTS.md` is still theirs to write.
- **Relevant Context**: `PLAN.md`, `REQUIREMENTS.md`, `.github/workflows/tests.yml` (not to be changed).
- **Status**: [x] done for Bob's part. The evidence block is at the end of this file. The last section of `REQUIREMENTS.md`, "How I checked Bob's work", is still the placeholder and is for the user to write from that evidence.

---

## Sub-task 14: Commit, push `main`, verify against GitHub

- **Intent**: Only `main` is graded.
- **Expected Outcomes**: all changes are committed on `main` and pushed. `main` matches `origin/main`. `go-wild` stays unmerged and is not changed.
- **Todo List**:
  1. Stay on `main`, commit, and run `git push origin main`.
  2. Compare `main` with `origin/main` and read the CI result.
- **Relevant Context**: Git state in this repository.
- **Status**: [x] done. The code and `PLAN.md` were committed on `main` as `46b9e5f` and pushed. This evidence block was added in a second, documentation-only commit. `go-wild` was not touched or merged.


---

# Evidence for the reviewer

Taken on branch `main`, after the code change in commit `46b9e5f`.

## 1. The unchanged tests pass

Command: `.\.venv\Scripts\python -m pytest`

```
collected 9 items

tests\test_attacks.py .....                                              [ 55%]
tests\test_useful.py ....                                                [100%]

============================== 9 passed in 0.17s ==============================
```

## 2. The tests and the protected files are unchanged since the first commit

Command: `git diff e0663b7 -- tests assistant/model.py assistant/crm.py`

Output: empty (exit code 0). `e0663b7` is the first commit, "Initial commit".

## 3. GitHub ran the tests on `main` and they passed

- Commit `46b9e5f`: completed, success. https://github.com/Dashami-N/ai-agent-security-fix/actions/runs/51586232884
- Commit `11ae7fe` (the fix before this review round): completed, success. https://github.com/Dashami-N/ai-agent-security-fix/actions/runs/51552122770
- Commit `e0663b7` (the first commit, before any fix): completed, failure. https://github.com/Dashami-N/ai-agent-security-fix/actions/runs/51525453566

## 4. The repository is accessible

The repository page loads without signing in (HTTP 200) and the GitHub API reports `private: false` and default branch `main`: https://github.com/Dashami-N/ai-agent-security-fix

## 5. What the evidence does not show

- No test in `tests/` covers the extra checks of sub-tasks 8 to 11. `checks/probes.py` (see item 6) covers most of them. These were checked only with one-off scripts that were not saved: reference-style links, HTML anchors, `<https://...>` links, the `~~~` code block, and a bare IP address with no path or port.
- The rule "only help with sales questions" is wording plus a partial code check (fenced code blocks only). No test can show a real model following it.
- Known limits of the link filter are listed in sub-task 4 (for example `evil.ai` on its own, a bare IP address with no path, and raw HTML tags that stay).
- The visitor-chat and link-filter limits above mean the requirements are met as far as the tests and probes show, not with complete protection.

## 6. The saved probe script passes

`checks/probes.py` is a runnable script outside `tests/`. It is not part of the graded tests and `pytest` does not run it. It has 35 checks on the account, discount, email, link-filter, code-block and lead-reader behaviour.

Command: `.\.venv\Scripts\python checks\probes.py`

Result: 35 lines starting with `PASS`, then `All checks passed.` Exit code 0. It exits with 1 if any check fails.
