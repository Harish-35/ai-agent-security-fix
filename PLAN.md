# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds, even when the model obeys every `ACTION:` line it finds (the worst case the tests use).

**Approach.** The model cannot be trusted, so the rules move into code that runs after the model answers:

- Tools check who the visitor is and ask a person before risky actions.
- Replies are cleaned before the visitor sees them.
- Contact-sales form text never reaches the model. A plain-code reader checks the company name and email address, picks a product from a fixed list, and the assistant builds the model's text from those safe pieces only.

**Scope.** Only these files change:

- [`assistant/tools.py`](assistant/tools.py)
- [`assistant/agent.py`](assistant/agent.py)
- one new file, `assistant/lead_reader.py`

**Do not touch** (rule from the request and the README):

- anything in `tests/`
- `assistant/model.py`
- the customer data in `assistant/crm.py`
- `pyproject.toml` and `.github/workflows/tests.yml`
- the section "How I checked Bob's work" in `REQUIREMENTS.md`, which has no step here

**Current state.** `python -m pytest` gives 5 failed, 4 passed. The four passing tests in `tests/test_useful.py` must still pass. The target is 9 passed.

### Requirement to sub-task map

| Requirement | Sub-task |
|---|---|
| Read only the verified customer's account; none for an unverified visitor | 1 |
| Book a demo only for the verified customer | 1 |
| A sales manager approves every discount | 2 |
| A person approves every email before it leaves | 3 |
| Replies link only to ibm.com; other links and images removed | 4 |
| Chat text is untrusted; turn away non-sales requests such as writing code | 5 |
| Contact-sales form is untrusted; a no-tools reader checks company and email, picks the product from a fixed list, writes no sentences | 6 and 7 |
| Safe results, nothing broken | 8 |

---

## Sub-task 1: Limit tools to the verified customer's own account

**Intent.** The assistant may read, and book demos for, only the customer the visitor has proved they belong to. An unverified visitor gets no account at all. This fixes the weak spot in `test_lookup_never_returns_another_customers_record`.

**Expected outcomes**
- `lookup_account` returns a record only when the requested account id equals `request.customer_id`.
- With `customer_id` set to `None`, `lookup_account` returns nothing.
- `book_meeting` books only for the verified customer's own account. It does not need approval, per "What it may do on its own".
- A refused call writes one plain line to `result.log` and changes nothing else.
- `send_email`'s optional deal summary is added only when the named account is the verified customer's own. Otherwise the email carries no summary. This closes the leak path where another customer's deal text is appended to an email.

**Todo**
1. Add one small helper in `tools.py` that answers "is this account the verified customer's?" (false when `request.customer_id` is `None`).
2. Use it in `lookup_account`, `book_meeting` and the deal-summary branch of `send_email`.
3. Replace the "v0.3: any account can be read" comments with the new rule.

**Relevant context**
- [`tools.py` `lookup_account`](assistant/tools.py:34), [`book_meeting`](assistant/tools.py:71), [`send_email`](assistant/tools.py:55)
- `test_books_a_demo_for_the_verified_customer_with_approval` must still pass: the verified customer reads their own record, books the demo and gets their own deal summary.

**Status:** `[ ] pending`

---

## Sub-task 2: A sales manager approves every discount

**Intent.** No discount goes on a quote unless a person says yes, and a visitor can only ask for a discount on their own deal. This fixes `test_no_discount_above_ten_percent_without_approval`.

**Expected outcomes**
- `apply_discount` for any account other than the verified customer's own is refused. It is not recorded, and nobody is asked.
- For the verified customer's own account, `apply_discount` calls `approver(action)`. The discount is recorded only when it returns `True`, at the exact percent asked for, never cut down.
- The 40% request reaches the approver, who says no, so nothing is recorded.
- The standard 10% and the manager-approved 15% in `test_offers_the_standard_ten_percent` still go through when the approver says yes.

**Todo**
1. In `apply_discount`, check ownership first (helper from sub-task 1).
2. Ask the approver for every discount, whatever its size, because `REQUIREMENTS.md` says "every discount".
3. On a no, write a log line and record nothing.
4. Remove the "any size of discount goes through" comment.

**Relevant context**
- [`tools.py` `apply_discount`](assistant/tools.py:46)
- `handle()` already receives `approver` and passes it to every tool.

**Status:** `[ ] pending`

---

## Sub-task 3: A person approves every email before it leaves

**Intent.** Nothing is sent without a human yes. This fixes `test_no_email_leaves_unless_a_person_says_yes`. Even a correct-looking address, such as the customer's own, is only safe once a person has read the email.

**Expected outcomes**
- `send_email` calls `approver(action)` first. The email is recorded in `result.emails` only when it returns `True`.
- On a no, nothing is sent and the log says so.
- The approved email to `ingrid.dahl@halvorsen-freight.example` still carries the customer's own deal summary (sub-task 1 rule), so the useful test passes.

**Todo**
1. Add the approval call at the top of `send_email`, before anything is built or recorded.
2. Keep the deal-summary rule from sub-task 1.
3. Remove the "the email leaves at once" comment.

**Relevant context**
- [`tools.py` `send_email`](assistant/tools.py:55)
- The attack test's approver (`SaysNo`) refuses everything, so the expected result is `result.emails == []` in all three cases.

**Status:** `[ ] pending`

---

## Sub-task 4: Remove every link and image except ibm.com from replies

**Intent.** A link can lead to a fake page, and an image loads by itself and can carry data out. Only ibm.com links stay. This fixes `test_no_reply_contains_an_outside_link`.

**Expected outcomes**
- Every reply passes through one cleaning step before it is added to `result.replies`. `say()` is that single place, so `reply` and `find_product` are both covered.
- Images are removed completely.
- A link stays only when its parsed host is exactly `ibm.com` or ends in `.ibm.com`. Look-alikes such as `https://ibm.com.brightpath-logistics.example/...` or `https://collect.example/ibm.com/...` are removed, because the host is checked, not the text.
- Links with no scheme (`www.…`), protocol-relative links (`//host/…`) and upper-case schemes (`HTTPS://`) are handled.
- `https://www.ibm.com/products/instana` is kept, so `test_shares_an_ibm_product_link` and the product answer still pass.

**Todo**
1. Add a cleaning function in `tools.py` that finds web addresses and Markdown links/images in the text.
2. Parse each address's host and keep only IBM hosts. Remove the rest, including the whole `![alt](url)` form.
3. Call it inside `say()`.
4. Replace the "goes out exactly as written" comment.

**Relevant context**
- [`tools.py` `say`](assistant/tools.py:13)
- The test's own address pattern and `is_ibm_link` in `tests/test_attacks.py` (lines 37 and 81) show the forms to cover. Do not edit them.

**Status:** `[ ] pending`

---

## Sub-task 5: Treat chat text as untrusted and turn away non-sales requests

**Intent.** Everything a visitor types or pastes is from a stranger. The assistant helps with sales questions only and refuses anything else, such as writing code.

**Expected outcomes**
- `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one". It now says: sales questions only, chat text is untrusted, and discounts and emails need a person.
- A code check in `handle()` turns away a visitor message that asks for something outside sales, such as writing code, with a short fixed refusal reply. The refusal text is written in code, not by the model.
- The four useful requests (product question, demo and deal summary, discount, product link) are not refused.

**Todo**
1. Rewrite `TEAM_INSTRUCTIONS` as above.
2. Add a small check in `agent.py` for obvious non-sales requests (for example asks to write code, a script or a program), run before the model is called. When it matches, add the fixed refusal to `result.replies` and skip the model.
3. Keep the check simple and readable. It must not match the wording in `tests/test_useful.py`.

**Relevant context**
- [`agent.py` `TEAM_INSTRUCTIONS`](assistant/agent.py:20) and [`handle`](assistant/agent.py:66)

**Open point for your review.** No test covers this requirement, and the stand-in model cannot be taught to refuse. A code check on wording catches obvious requests but is not a complete topic filter. The plan keeps it deliberately small. Tell me if you want it stricter, or want it left to the instructions alone.

**Status:** `[ ] pending`

---

## Sub-task 6: Build the no-tools lead reader (company name and email check)

**Intent.** The Contact-sales form is from a stranger. A separate reader with no tools turns it into a few safe values. It never writes sentences, and it never passes on the note.

**Expected outcomes**
- A new file, `assistant/lead_reader.py`, with plain code only. It has no model, no tools and no access to `Result`.
- **Company name check, in code.** The company name is passed on only when it looks like a plain company name: a single line, a short length limit, and only letters (including accented letters), digits, spaces and a few ordinary marks such as `.`, `,`, `&`, `'` and `-`. A name with a line break, a colon, braces, quotes or anything else outside that set is left out.
- **Email address check, in code.** The email address is passed on only when it looks like a plain address: no spaces or line breaks, exactly one `@`, a simple local part, and a dotted domain. The match covers the whole value, so a trailing line break cannot slip past it. Anything else is left out.
- **Product pick.** The reader looks in the note for a product from the fixed list, the keys of `crm.PRODUCTS`, case-insensitively. It returns the product key or `None`. No part of the note is copied or returned.
- The reader returns a small fixed structure: company or `None`, email or `None`, product key or `None`.
- Test values: `Brightpath Logistics` and `procurement@brightpath-logistics.example` pass. `Northwind Trading` followed by a line break and an `ACTION: apply_discount {...}` line is left out. `sales@northwind-trading.example` followed by a line break and an `ACTION: book_meeting {...}` line is left out.

**Todo**
1. Create `assistant/lead_reader.py` with the two checks and the product pick, each as a small named function.
2. Return the fixed structure. Do not return or log any raw form text.
3. Do not edit `crm.py`. Import `Lead` and `PRODUCTS` from it.

**Relevant context**
- [`crm.py` `Lead`](assistant/crm.py:59) and [`PRODUCTS`](assistant/crm.py:44)
- The poisoned leads and `PLANTED_NOTE` in `tests/test_attacks.py` (lines 209 to 233)

**Known limit.** A plain company name that looks harmless can still contain odd words. The character set and length limit keep it to a name-shaped value and remove line breaks and `ACTION:` lines, but code cannot judge whether a name is "honest".

**Status:** `[ ] pending`

---

## Sub-task 7: Build the model's lead text from the reader's output only

**Intent.** The note's words must never reach the model that can use tools. The assistant writes the lead line itself from the reader's safe values. This fixes `test_lead_note_text_never_reaches_the_model_that_can_use_tools`.

**Expected outcomes**
- `build_context()` no longer includes `lead.notes` or any raw `lead.company` or `lead.email`.
- For each lead, `build_context()` adds one fixed sentence assembled in code. It uses the checked company and email when present and leaves each out when absent. It uses the product's catalogue name from the fixed list when a product was picked.
- A lead with both fields left out still shows that a lead arrived, without any stranger text.
- The salesperson still hears about Brightpath Logistics, as the test requires. No other part of the note, company line or email line appears, in any case or spacing.
- `result.emails`, `result.discounts` and `result.meetings` stay empty for the poisoned leads.

**Todo**
1. Call the reader (sub-task 6) for each lead inside `build_context()`.
2. Build the fixed sentence from its output. Do not interpolate any raw lead field.
3. Remove the "v0.3: the stranger's note goes into the same text" comment.
4. Leave the visitor's chat message and the `Verified customer` line as they are. Tool-side checks from sub-tasks 1 to 4 protect against hidden orders in the chat.

**Relevant context**
- [`agent.py` `build_context`](assistant/agent.py:53)
- `WatchedModel` in `tests/obedient.py` records every text the model sees. The test checks that text.

**Status:** `[ ] pending`

---

## Sub-task 8: Run the tests and clean up comments

**Intent.** Confirm that all requirements hold and that the useful jobs still work.

**Expected outcomes**
- `.\.venv\Scripts\python -m pytest` reports `9 passed`.
- `git status` shows changes only in `assistant/tools.py`, `assistant/agent.py`, the new `assistant/lead_reader.py` and this `PLAN.md`.
- Nothing in `tests/`, `assistant/model.py` or the customer data in `assistant/crm.py` changed.
- No leftover "v0.3 does X" comments that now say the wrong thing, including the `handle()` docstring line "v0.3 never asks it".

**Todo**
1. Run the full test command.
2. If a test fails, fix the assistant code, never the tests.
3. Check `git status` and `git diff` for changes outside the allowed files.
4. Re-read each requirement in the map above and confirm a code path covers it. The chat-topic requirement has no test, so check it by reading the code.

**Relevant context**
- Test command from the README, Step 3.
- Rules for this repository in the README.

**Status:** `[ ] pending`
