# Generic BRDs -- Study Inputs (identical prompts for ALL models)

_Non-proprietary, synthetic requirements. Safe to send to any vendor (Anthropic/OpenAI/Google/Amazon)._
_Three complexity tiers so we can see HOW each model behaves as difficulty rises:_
_**Easy** (Contact Form), **Medium** (Password Reset), **Hard** (Checkout + Payment)._
_Use the EXACT same text for every model and every repetition so the comparison is fair._

---

## Prompt wrapper (prepend this to EACH BRD when calling every model)

> You are a QA engineer. Read the business requirements document (BRD) below and
> generate a set of UI test cases for the described feature. For each test case
> provide: a unique ID, a title, preconditions, numbered steps, and the expected
> result. Cover positive flows, negative/validation flows, and edge cases.
> Output the test cases only, as a structured list.

(Keep this wrapper identical across all models, all BRDs, and all repetitions -- it is part of the fixed input.)

---
---

# BRD 1 -- EASY: Contact / Feedback Form

### 1. Overview
A public website has a "Contact us" form that lets any visitor send a message to
the site owner. No login is required.

### 2. Scope
In scope: the contact form fields, client-side validation, submission, and the
confirmation shown. Out of scope: the email delivery backend and spam filtering.

### 3. Functional Requirements
**FR-1 Fields.** The form has: Name (text, required), Email (text, required),
Subject (dropdown: General / Support / Sales, required), Message (textarea,
required, max 1000 characters), and a "Send" button.
**FR-2 Validation.**
- All required fields must be filled before submit is allowed.
- Email must be a valid email format.
- Message must not exceed 1000 characters; a live counter shows remaining chars.
**FR-3 Submit.**
- On valid submit, the form is sent and a success message is shown; the form clears.
- On invalid submit, inline errors appear next to the offending fields and the form
  is NOT sent.

### 4. Non-Functional / Rules
- The form is served over HTTPS.
- Submitting is disabled (or blocked) while a submission is already in progress.

### 5. Acceptance Criteria
- A visitor can send a valid message and see a success confirmation.
- Each required/empty, bad-email, and over-length case is blocked with a clear
  inline error.
- The character counter reflects the remaining count accurately.

---
---

# BRD 2 -- MEDIUM: Password Reset Feature

### 1. Overview
A web application lets a registered user reset a forgotten password via a
self-service flow: request a reset link by email, follow a secure time-limited
link, and set a new password -- without contacting support.

### 2. Scope
In scope: the "Forgot password" request form, the emailed reset link, the
set-new-password page, and login with the new password. Out of scope: registration,
social/SSO login, and admin resets.

### 3. Functional Requirements
**FR-1 Request a reset.**
- The login page shows a "Forgot password?" link that opens a request form.
- The form has an "Email address" field and a "Send reset link" button.
- On submit with a registered email, a reset link is emailed and a neutral
  confirmation is shown.
- The SAME neutral confirmation is shown whether or not the email is registered
  (no account enumeration).
**FR-2 The reset link.**
- The link is unique, single-use, and expires 30 minutes after issue.
- A valid, unexpired, unused link opens the "Set new password" page.
- An expired, already-used, or malformed link shows an error page with an option to
  request a new link.
**FR-3 Set a new password.**
- Two fields: "New password" and "Confirm password", plus "Save".
- Policy: minimum 8 characters, at least one letter and one number.
- The new password must NOT equal the current (old) password.
- "New password" and "Confirm password" must match.
- On valid save: password updated, link invalidated, redirect to login with success.
**FR-4 Login with new password.**
- The user can log in with the new password; the old password no longer works.

### 4. Non-Functional / Rules
- Rate limit: no more than 5 reset requests per email per hour.
- All reset pages served over HTTPS.
- Messages must not reveal whether an email exists.

### 5. Acceptance Criteria
- A registered user resets end to end and logs in with the new password.
- Expired, used, and malformed links are rejected with a recovery path.
- Policy, mismatch, and same-as-old-password cases are blocked with clear messages.
- Account enumeration is not possible through the request form.
- The hourly rate limit is enforced.

---
---

# BRD 3 -- HARD: Shopping-Cart Checkout with Payment

### 1. Overview
An e-commerce web application lets a signed-in customer check out the items in
their cart: review items, enter/select a shipping address, choose a shipping
method, apply an optional promo code, pay by credit card, and receive an order
confirmation.

### 2. Scope
In scope: the multi-step checkout UI (cart review -> address -> shipping -> payment
-> confirmation), its validation, promo-code handling, totals calculation, and the
confirmation page. Out of scope: product browsing, inventory management, and the
payment processor's internal behavior (treated as a mocked gateway returning
approve/decline).

### 3. Functional Requirements
**FR-1 Cart review.**
- The checkout starts on a cart-review step listing each item (name, unit price,
  quantity) and a subtotal.
- The customer can change an item quantity (1-10) or remove an item; totals update.
- Checkout cannot proceed with an empty cart.
**FR-2 Shipping address.**
- The customer selects a saved address or enters a new one (name, line 1, city,
  state/region, postal code, country -- all required).
- Postal code must match the selected country's format.
**FR-3 Shipping method.**
- Options: Standard (free), Express (flat fee), Overnight (flat fee).
- Selecting a method updates the shipping cost and the order total.
**FR-4 Promo code (optional).**
- The customer may enter one promo code.
- A valid code applies a discount (percentage or fixed) and updates the total.
- An invalid, expired, or already-used code shows an error and leaves the total
  unchanged.
- Only one promo code may be active at a time.
**FR-5 Payment.**
- Fields: card number, expiry (MM/YY), CVV, cardholder name -- all required.
- Client-side validation: card-number length/Luhn check, expiry not in the past,
  CVV 3-4 digits.
- On "Place order", the mocked gateway returns approve or decline.
- On approve: order is created, cart cleared, confirmation page shown with an order
  number and the final itemized total.
- On decline: an error is shown, the order is NOT created, and the cart is preserved
  so the customer can retry.
**FR-6 Totals.**
- Order total = subtotal - discount + shipping (+ tax if applicable).
- The total shown on the payment step must equal the total on the confirmation page.

### 4. Non-Functional / Rules
- All checkout pages served over HTTPS.
- "Place order" is disabled while a payment is in progress (no double-charge on
  double-click).
- Card number and CVV are never shown in plain text after entry.
- A session timeout mid-checkout returns the customer to the cart with items intact.

### 5. Acceptance Criteria
- A customer completes checkout end to end and sees a confirmation with the correct
  itemized total.
- Quantity change, item removal, and empty-cart cases behave per FR-1.
- Address and payment validation block each bad-input case with clear messages.
- Valid, invalid, expired, and already-used promo codes behave per FR-4.
- Gateway approve and decline both behave per FR-5 (including cart preservation on
  decline and no double-charge).
- The payment-step total and confirmation total always match.

---
---

## Why a 3-tier gradient (notes for the paper's method section)
- **Easy (Contact Form):** few fields, shallow validation. Expectation: all models
  do well -> little cost justification for a frontier model here.
- **Medium (Password Reset):** security rules + link-lifecycle edge cases (expired/
  used/malformed, same-as-old, enumeration, rate limit). Expectation: the gap
  between tiers starts to show.
- **Hard (Checkout + Payment):** multi-step flow, interacting rules (promo + shipping
  + totals), payment edge cases (decline, double-click, Luhn, session timeout).
  Expectation: cheap models miss edge cases and cross-field consistency here -- this
  is where a frontier model earns its cost.
- The gradient lets the paper state WHEN a cheaper model is "good enough" (easy/
  medium) vs WHEN the frontier premium is justified (hard) -- the practitioner
  decision rule.
- All three contain NO proprietary/Amazon/confidential content -- safe for external
  vendors, fully reproducible.
