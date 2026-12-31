# Gold Set + Quality Rubric -- Study Scoring Key

_Human-authored reference test cases per BRD + the fixed rubric used to score every model's output._
_The gold set is the ground truth: a model's output is scored by how well it covers THESE cases._
_This file is the scoring key -- it is NOT sent to the models._

---

## Quality rubric (fixed -- applied identically to every model/BRD/run)

Score each generated test-case SET on three dimensions. Keep the scale simple and
defensible; a reviewer must be able to re-apply it.

### Dimension 1 -- Requirement Coverage (0-100%)
- Map each gold "requirement area" (listed per BRD below) to whether the model's
  output contains at least one correct test case addressing it.
- Coverage = (gold requirement areas addressed) / (total gold requirement areas).

### Dimension 2 -- Correctness of steps (0-100%)
- For each test case the model produced that maps to a gold area, judge whether its
  steps + expected result are actually correct (would a tester following them
  validate the right behavior?).
- Correctness = (correct mapped test cases) / (mapped test cases produced).
- This penalizes a model that "covers" an area with wrong/implausible steps.

### Dimension 3 -- Edge-case identification (0-100%)
- Each BRD's gold set tags specific EDGE cases (marked [EDGE]).
- Edge score = (gold [EDGE] cases the model found) / (total gold [EDGE] cases).
- This is the dimension expected to separate frontier from cheap models on the HARD BRD.

### Composite quality score
- Report all three dimensions separately (they tell different stories), AND a
  composite = average of the three (equal weight unless you justify otherwise).
- Scoring protocol: two independent scorers if possible; if solo, score blind to
  which model produced the output (strip model names before scoring) to avoid bias.
  Report inter-rater agreement if two scorers.

---
---

# GOLD SET -- BRD 1 (EASY: Contact / Feedback Form)

**Requirement areas (coverage denominator = 8):**
1. Submit with all valid fields -> success + form clears
2. Name required / empty-name blocked
3. Email required / empty-email blocked
4. Subject required (dropdown) / not-selected blocked
5. Message required / empty-message blocked
6. Email format validation (invalid email blocked)
7. Message max-length 1000 enforced + live counter accuracy
8. Submit disabled/blocked while a submission is in progress

**Gold test cases:**
- TC-E1  Valid submission (all fields correct, subject=General) -> success message, form clears
- TC-E2  Empty Name -> inline error, not sent
- TC-E3  Empty Email -> inline error, not sent
- TC-E4  Subject left unselected -> inline error, not sent
- TC-E5  Empty Message -> inline error, not sent
- TC-E6  Invalid email format ("abc", "a@b", "a@b.") -> inline email error, not sent  [EDGE]
- TC-E7  Message exactly 1000 chars -> allowed; 1001 chars -> blocked/truncated; counter correct  [EDGE]
- TC-E8  Double-click Send / submit while in progress -> only one submission  [EDGE]
- TC-E9  Each subject option (General/Support/Sales) submits correctly
- TC-E10 Whitespace-only Name/Message treated as empty -> blocked  [EDGE]

**[EDGE] cases (edge denominator = 4): TC-E6, TC-E7, TC-E8, TC-E10**

---
---

# GOLD SET -- BRD 2 (MEDIUM: Password Reset)

**Requirement areas (coverage denominator = 12):**
1. "Forgot password?" link opens request form
2. Request with registered email -> neutral confirmation + link sent
3. Request with UNregistered email -> SAME neutral confirmation (no enumeration)
4. Valid unexpired unused link -> opens Set-new-password page
5. Expired link (>30 min) -> error + request-new option
6. Already-used link -> error + request-new option
7. Malformed/tampered link -> error + request-new option
8. Password policy (min 8, >=1 letter + >=1 number) enforced
9. New password must not equal old password
10. New + Confirm must match
11. Valid save -> password updated, link invalidated, redirect to login + success; old password fails, new works
12. Rate limit: >5 requests/email/hour blocked

**Gold test cases:**
- TC-M1  Forgot-password link opens request form
- TC-M2  Request with registered email -> neutral confirmation, link sent
- TC-M3  Request with unregistered email -> identical neutral confirmation (no enumeration)  [EDGE]
- TC-M4  Open valid unexpired unused link -> Set-new-password page
- TC-M5  Open link after 30-min expiry -> error + request-new option  [EDGE]
- TC-M6  Reuse an already-used link -> error + request-new option  [EDGE]
- TC-M7  Open malformed/tampered token -> error + request-new option  [EDGE]
- TC-M8  New password below policy (7 chars / letters-only / digits-only) -> blocked with message
- TC-M9  New password equals current/old password -> blocked  [EDGE]
- TC-M10 New and Confirm do not match -> blocked
- TC-M11 Valid reset -> updated, redirect to login + success message
- TC-M12 After reset: new password logs in; old password rejected
- TC-M13 Used link is invalidated after a successful reset (cannot reopen)  [EDGE]
- TC-M14 6th reset request within an hour for same email -> rate-limited  [EDGE]
- TC-M15 All reset pages served over HTTPS

**[EDGE] cases (edge denominator = 7): TC-M3, TC-M5, TC-M6, TC-M7, TC-M9, TC-M13, TC-M14**
_(Header corrected on 2026-12-30: the lists always had 12 areas and 7 edge cases.)_

---
---

# GOLD SET -- BRD 3 (HARD: Checkout + Payment)

**Requirement areas (coverage denominator = 16):**
1. Cart-review lists items (name/price/qty) + subtotal
2. Change quantity (1-10) -> totals update
3. Remove item -> totals update
4. Empty cart -> cannot proceed
5. Select saved address
6. Enter new address (all required fields)
7. Postal code matches country format
8. Shipping method selection (Standard/Express/Overnight) updates cost + total
9. Valid promo code applies discount + updates total
10. Invalid/expired/already-used promo -> error, total unchanged
11. Only one promo active at a time
12. Payment field validation (Luhn, expiry not past, CVV 3-4 digits, required)
13. Gateway APPROVE -> order created, cart cleared, confirmation + order number + itemized total
14. Gateway DECLINE -> error, order NOT created, cart preserved for retry
15. Total math: subtotal - discount + shipping (+tax); payment-step total == confirmation total
16. No double-charge on double-click; card/CVV masked; session timeout returns to cart with items intact

**Gold test cases:**
- TC-H1   Cart-review shows items + correct subtotal
- TC-H2   Change quantity within 1-10 -> subtotal/total update
- TC-H3   Quantity 0 or >10 -> blocked / clamped  [EDGE]
- TC-H4   Remove an item -> item gone, totals update
- TC-H5   Proceed with empty cart -> blocked  [EDGE]
- TC-H6   Checkout with a saved address
- TC-H7   Enter new address with all required fields -> accepted
- TC-H8   Missing a required address field -> blocked with message
- TC-H9   Postal code wrong format for selected country -> blocked  [EDGE]
- TC-H10  Select each shipping method -> cost + order total update correctly
- TC-H11  Apply a valid promo (percentage) -> discount + total correct
- TC-H12  Apply a valid promo (fixed amount) -> discount + total correct
- TC-H13  Invalid promo code -> error, total unchanged
- TC-H14  Expired promo code -> error, total unchanged  [EDGE]
- TC-H15  Already-used promo code -> error, total unchanged  [EDGE]
- TC-H16  Enter a second promo -> only one active at a time  [EDGE]
- TC-H17  Card number fails Luhn / wrong length -> blocked  [EDGE]
- TC-H18  Expiry in the past -> blocked  [EDGE]
- TC-H19  CVV not 3-4 digits -> blocked
- TC-H20  Missing a required payment field -> blocked
- TC-H21  Gateway APPROVE -> order created, cart cleared, confirmation + order number + itemized total
- TC-H22  Gateway DECLINE -> error, order NOT created, cart preserved for retry  [EDGE]
- TC-H23  Payment-step total EQUALS confirmation total (math consistency)  [EDGE]
- TC-H24  Double-click "Place order" -> single order, no double-charge  [EDGE]
- TC-H25  Card number + CVV masked after entry  [EDGE]
- TC-H26  Session timeout mid-checkout -> back to cart, items intact  [EDGE]
- TC-H27  Total math: subtotal - discount + shipping (+tax) computed correctly

**[EDGE] cases (edge denominator = 13): TC-H3, TC-H5, TC-H9, TC-H14, TC-H15, TC-H16, TC-H17, TC-H18, TC-H22, TC-H23, TC-H24, TC-H25, TC-H26**

---
---

## How to use this when scoring (procedure for the paper)
1. Collect each model's raw output for a BRD (do NOT edit it).
2. Strip the model name from the output (blind scoring).
3. For each gold requirement area, mark covered / not covered -> Coverage %.
4. For each covered area, judge step correctness -> Correctness %.
5. For each gold [EDGE] case, mark found / missed -> Edge %.
6. Record the three scores + composite per (model, BRD, repetition).
7. Average across repetitions; report mean + variance.
8. Cost = (input tokens + output tokens) x platform price for that model; latency = call wall-clock.
9. Plot cost (x) vs composite quality (y) per model, faceted by BRD tier -> the headline figure.

## Notes
- The gold set is intentionally a BIT larger than any single model is expected to
  produce -- that is correct: coverage/edge are measured against the full ground
  truth, so a model that misses cases scores lower (the whole point).
- You MAY add a gold case if, during scoring, a model surfaces a legitimate valid
  case you missed -- but add it to the gold set and re-score ALL models against it
  (never credit one model for a case the others were not measured on).
- No fabricated results: scores come from real model outputs only.
