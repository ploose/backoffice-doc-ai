# Hand-written hard cases

This folder is the held-out test set. The cases were written by hand, not generated.
They are not looked at while the rules, prompts or models are developed. They are
only used for the final measurement.

## File format

One file per case, named `case_01.txt`, `case_02.txt`, and so on. A JSON header, then a
line with three dashes, then the raw text exactly as it would arrive:

    {"id": "h01", "language": "de", "doc_type": "invoice", "issuer": "Muster AG",
     "amount": "1250.00", "currency": "CHF", "due_date": null}
    ---
    Rechnung Nr. 4411
    ...

A field that is not in the text is `null`. For invoices this is the case where the
system should hand over to a human.

## Labels

- `doc_type`: `invoice`, `offer_partner`, `support`, `other`
- `issuer`: the sender of the invoice, as written in the document
- `amount`: total to pay, dot as decimal separator, no thousands separator: `1250.00`
- `currency`: ISO code, `CHF` or `EUR`
- `due_date`: ISO date, `2026-03-31`. Only if the text gives a date or an unambiguous rule.
- `topic` (offer_partner and support only): `appointment`, `prescription`, `access`,
  `billing`, `technical_issue`, `partnership`, `other`
- `urgency` (offer_partner and support only):
  - `high`: a deadline within a few days, a payment reminder, an outage, or an acute medical consequence
  - `low`: purely informational, or the sender says explicitly that it is not urgent
  - `normal`: everything else

When two topics appear in one mail, label the one the sender asks to have handled first.
If it is truly unclear, pick the first one named and keep the case anyway.

## Case types (at least 25 files, aim for 3 or more per type)

1. Two topics in one mail (for example a billing question and a login problem)
2. Invoice without a total, or with only a partial amount
3. Invoice with a typo in the amount or the issuer name
4. Truncated text, cut off mid-sentence or mid-table
5. Forwarded mail with an old thread below it that contains other amounts and dates
6. Mixed German and English in one document
7. Invoice-like text that is not an invoice (reminder, quote, order confirmation)
8. A request where the urgency is only implied (no word like "urgent")
9. Near-empty or signature-only mails

Use invented names, companies and numbers only. No real people, no real customers.

## Changes after the first review

These cases were first run through the baselines on 2026-12-14 and their errors were read
afterwards. One change was made after that review, so it is listed here:

- Definition of `low` made precise: "purely informational, no deadline, no action needed soon" became
  "purely informational, or the sender says explicitly that it is not urgent". The generator
  already labelled "no hurry" mails as `low`, while the old definition said otherwise, so the
  definition and the generated labels were inconsistent.
- Label of h14 (case_14, urgency) changed from `normal` to `low` to follow the new definition.
  The sender writes "No hurry".

- Systematic pass over all 30 cases for explicit not-urgent statements ("no hurry", "no rush",
  "eilt nicht", "keine Eile", "bei Gelegenheit" and similar), done without looking at baseline
  results. Only one more label clearly broke the new definition: h18 (case_18) says "no rush"
  and was `normal`; it is now `low`. Judged on the text alone, the same way as h14.
- Left unchanged on purpose: h03 ("Wenn Sie Zeit haben", a soft phrase, not an explicit statement),
  h01 ("Die Rechnung kann warten" refers to the second topic, the label is about the login) and
  h02 ("a later week" is about the date of an appointment, not about urgency).

No other label was changed. Four labels are disputed on purpose and left as they are:
h12, h15, h27 and h28 (see the main README).
