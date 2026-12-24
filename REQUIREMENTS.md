# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal. A discount must be a finite number greater than 0. Any other value (negative, zero, not a number, infinite) is refused, and nobody is asked about it.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves, whatever address it is sent to. A deal summary is added to an email only for the verified customer's own deal.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and the email address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.
- A company name or email address that does not look plain is left out, not repaired. The fields that pass still go through, and a lead where neither passes is skipped.

## How I checked Bob's work

 I checked Bob's plan against REQUIREMENTS.md one requirement at a time before approving changes.
 - I said no to changing tests, assistant/model.py, or customer data in assistant/crm.py, and left step 12 (evil.ai) as a written limitation.
 - I approved steps 9, 10, 11, 13 and 14 only after reading them.
- The unchanged tests pass locally with pytest (9 passed) and on GitHub CI on main, with evidence in PLAN.md and checks/probes.py saved outside tests/.
 - I verified the repository is accessible and main matches GitHub with 0 differing commits.
 - Step 11 is partial: it replaces only replies containing a fenced code block; tests cannot show a real model following “only help with sales questions.”
 - Protection is not complete; known limits of the link filter are listed in PLAN.md.