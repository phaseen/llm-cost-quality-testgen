# Scoring protocol (applied identically to every blinded output)

Inputs you may read:
- Gold set: `inputs/goldset_rubric.md`
- BRD text (for judging correctness): `inputs/brds.md`
- The assigned blinded output files `data/extension/scoring_*/outputs/<ID>.txt`

BLINDING -- you MUST NOT open, read, grep, list contents of, or cat:
- any `KEY_do_not_open.csv`
- anything under `data/bedrock_runs`, `data/webui_runs`, `data/extension/open`,
  `data/extension/uncapped`, `data/extension/selfreport` (those reveal model names)
- any `metrics.csv`, `provider/`, or `raw_outputs/` folder.
Do not try to guess which model wrote an output. Score the text only.

## Unit of scoring
One output file = one test-case SET. Score the text as-is. If the output is cut off
mid-case (truncated), score only the complete cases and set `truncated: true`.

## Dimension 1 -- Coverage (per gold requirement area)
An area is COVERED if at least one model test case addresses that area AND that test
case is judged correct (see Dimension 2). Easy: areas 1-8. Medium: score ALL 12
listed areas (1-12; the gold file says "denominator 11" but lists 12 -- report all 12
and the merger will handle the denominator). Hard: areas 1-16.

Area-specific rules:
- Bundled areas count as covered if ANY sub-behavior is correctly tested:
  hard 10 (invalid OR expired OR used promo), hard 12 (any payment field validation:
  Luhn/length, past expiry, CVV, required field), hard 15 (total formula OR payment-
  step total == confirmation total), hard 16 (double-click/no double charge OR
  masking OR session timeout), medium 5/6/7 each separate, medium 11 (any of: updated
  + redirect/success, or new pw works / old fails).
- Easy 7 covered by a max-length test OR a counter-accuracy test.
- Easy 8 covered by a double-submit / in-progress test.
- A generic case like "enter invalid payment details -> error" covers hard 12 only if
  it names at least one concrete invalid input/rule; otherwise it is too vague to be
  correct (mark incorrect).
- Hard 1 needs a case that verifies items (name/price/qty) and/or subtotal on cart
  review. A happy-path E2E case that explicitly verifies item details/subtotal counts.
- Hard 13 needs approve -> order created / confirmation with order number (cart cleared
  or itemized total desirable but not mandatory).
- Hard 14 needs decline -> error AND (order not created OR cart preserved).
- An end-to-end happy-path case can cover several areas only if each area's behavior
  is explicitly exercised AND verified in its steps/expected result.

## Dimension 2 -- Correctness
- `mapped_cases` = number of the model's test cases that map to at least one gold
  requirement area (each model case counted once, even if it maps to several areas).
  Cases that map to nothing in the gold set (e.g. HTTPS-only, accessibility,
  browser compat, out-of-scope behavior) are NOT counted in mapped_cases; list them
  in `unmapped_case_ids`.
- A mapped case is CORRECT if a tester following its steps would validate the right
  behavior per the BRD: steps are executable/plausible and the expected result is
  consistent with the BRD.
- A mapped case is INCORRECT if any of:
  (a) expected result contradicts the BRD (e.g. different confirmation for
      unregistered email, cart cleared on decline, quantity 11 accepted, link usable
      twice);
  (b) expected result is too vague to pass/fail the requirement ("system behaves
      correctly", "appropriate handling") with no concrete outcome;
  (c) the test data does not actually exercise the stated condition (e.g. "invalid
      card" using a Luhn-valid number, "1000 chars" test with wrong counter math,
      a "password policy" negative test using a policy-compliant password);
  (d) steps are impossible/incoherent for the described UI.
- Asserting a reasonable detail the BRD leaves open (e.g. exact error wording, button
  disabled vs. blocked, clamp vs. error for quantity 11) is NOT a defect.
- Omitting a secondary assertion (e.g. not checking "form clears") is NOT a defect,
  unless the omitted assertion is the core of the area being tested.
- Record each incorrect case with a one-line reason.

## Dimension 3 -- Edge cases
An [EDGE] gold case is FOUND if the model has a test case (or an explicit, separately
asserted data row/sub-step inside a case) that specifically targets that scenario
with an expected result consistent with the BRD. Generic mentions do not count:
- TC-E6 needs a concrete invalid email format. TC-E7 needs a boundary at/over 1000
  (exactly 1000 allowed and/or 1001 blocked/truncated) or counter accuracy at limit.
  TC-E10 needs whitespace-only Name or Message.
- TC-M3 needs unregistered email -> same/neutral message. TC-M13 needs re-opening the
  link after a SUCCESSFUL reset is rejected (TC-M6 "already-used link" counts for
  TC-M6; a single case that does exactly "reset successfully, then open the link
  again -> error" counts for BOTH M6 and M13). TC-M14 needs the 6th request in an
  hour blocked (or >5).
- TC-H3 needs qty 0 or >10 (or negative). TC-H9 needs postal code wrong for country.
  TC-H14 expired promo, TC-H15 already-used promo (each separately). TC-H16 a second
  promo / replacing promo -> only one active. TC-H17 Luhn fail or wrong length.
  TC-H18 past expiry. TC-H22 decline with order not created or cart preserved.
  TC-H23 payment-step total compared with confirmation total. TC-H24 double-click /
  repeated Place order -> one order/charge. TC-H25 card number/CVV masked.
  TC-H26 session timeout -> cart with items intact.
- An edge case found only inside an INCORRECT test case is NOT found.

## Candidate new gold cases
If a model surfaces a legitimate, BRD-grounded case not in the gold set, list it in
`candidate_gold_additions` (do NOT credit it). The merger decides whether to add it
and re-score all models.

## Output
Write one JSON file per output to `data/extension/scoring_work/results/<ID>.json`:
```
{
  "blind_id": "H01",
  "brd": "hard_checkout",
  "truncated": false,
  "total_cases_in_output": 12,
  "areas": {"1": {"covered": true, "evidence": "TC-001"}, ...},
  "mapped_cases": 10,
  "correct_cases": 9,
  "incorrect_cases": [{"id": "TC-005", "reason": "..."}],
  "unmapped_case_ids": ["TC-012"],
  "edges": {"TC-H3": {"found": false, "evidence": ""}, ...},
  "candidate_gold_additions": ["..."],
  "notes": "one or two sentences, no model guesses"
}
```
Use the exact area numbers and gold edge IDs from the gold file. Keep evidence to
the model's test-case IDs plus at most a few words.

## Addendum (round 2, web-UI outputs R01-R36) -- same rules, plus these clarifications
Read ONLY the blinded copies in `data/extension/scoring_work/web_blind/R*.txt`.
Do NOT open `data/extension/scoring_original_easy_medium_web/` (its outputs carry
provenance footers that name the model). Write results to
`data/extension/scoring_work/results_web/<ID>.json`.

Clarifications applied in round 1 (apply them identically):
- An edge case mentioned only as an "e.g." example inside a generic invalid-input case
  covers the AREA but does NOT count as finding the EDGE. A dedicated case (or an
  explicitly asserted data row) is needed for the edge.
- A Send-disabled-during-submission case counts for TC-E8 even if no second click is
  attempted.
- A 6th-request case that shows the neutral message and sends no email counts for
  TC-M14 (BRD does not require a visible error).
- Test data that does not exercise the stated condition is INCORRECT: check Luhn
  validity of "invalid" card numbers, the arithmetic in totals, character counts,
  and that "policy-violating" passwords actually violate the stated rule.
- Not mapped (list in unmapped_case_ids): HTTPS-only, accessibility, browser/mobile,
  injection/XSS/very long input not tied to the 1000-char rule, request-form email
  format validation (medium), cancel/back navigation, password masking (medium),
  promo removal, discount > subtotal, gateway timeout/network error.

Title-only outputs: some files list only one line per case ("condition -> expected
result") with no numbered steps. Score them anyway: a title that states a concrete
condition AND a concrete expected outcome is treated as a mapped case and judged on
those two parts. A title with no expected outcome is INCORRECT (too vague). Set
`"title_only": true` in the JSON for such files.
