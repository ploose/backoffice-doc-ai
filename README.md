# backoffice-doc-ai

Draft. The sections on results and error analysis follow once the measurements exist.

## Synthetic data

`scripts/generate_data.py` writes `data/generated.jsonl` (120 documents, seed 42). The test
`tests/test_synth.py` checks that the committed file is exactly what the generator produces.
All names, companies, numbers and IBANs are invented.

| Type | Documents | Gold fields |
|---|---|---|
| invoice | 40 | issuer, amount, currency, due date |
| offer_partner (offer request or partner mail) | 30 | topic, urgency |
| support | 35 | topic, urgency |
| other | 15 | none |

72 documents are German, 48 English. Topics: appointment, prescription, access, billing,
technical_issue, partnership, other. Urgency: low, normal, high (rules in `data/hard/README.md`).

### Invoice design (fixed before the first measurement, not changed afterwards)

Five layouts, each used about 8 times: formal letter with item list, short email, pipe-separated
table, payment slip, narrative letter without item list.

Four amount formats, each about 10 times:

| Format | Example | Currency position |
|---|---|---|
| Swiss | `CHF 1'250.00` | before |
| German | `1.250,00 CHF` or `1.250,00 €` | after |
| plain | `CHF 1250` (cents only if not zero) | before |
| English | `CHF 1,250.00` or `€1,250.00` | before |

Three date formats: `31.03.2026`, `2026-03-31`, `31. März 2026` or `March 31, 2026`.

Amount variants, out of the 40 invoices:

| Variant | Count | What the text contains | Gold amount |
|---|---|---|---|
| simple | 18 | one total | the total |
| breakdown | 12 | subtotal, VAT 8.1 %, total | the total |
| down payment | 4 | total, down payment, balance | the balance, i.e. what is still to pay |
| in words | 4 | total written out only, whole amounts, e.g. `eintausendzweihundertfünfzig Franken` | the number |
| no amount | 2 | "as per quote", no number | null (also when item prices could be added up) |

Due date: 31 invoices state a date, 6 state only a rule such as "net 30 days" (gold is the invoice
date plus the days), 3 state nothing (null).

Other gaps: 1 invoice has no issuer, 1 has amounts without any currency. The 2 invoices without an
amount have no currency either, so 3 of 40 invoices have a null currency.

Line items are listed in two layouts (letter and table), so those texts contain several amounts
besides the one that is labelled.

### What this data cannot tell you

The generator uses a handful of templates. A rule set that is tuned on it will look better than it
is. This is why the hand-written cases in `data/hard/` exist and are kept apart.

## Evaluation protocol

The 30 cases in `data/hard/` were held out while the baselines were built. They were first run on
2026-12-14, after the generated-data results and a written expectation (`results/expectation_hard_set.md`)
were committed. The result is in `results/baseline_hard.json`.

From that run on, the cases are known: the errors of the baselines were read case by case.
Everything built afterwards (prompts, rules, models) is developed only against the schema and the
generated data, not against these errors. Any later change to a rule or label that was triggered
by a hard case is listed here with the before and after figures, because from then on the hard
set is no longer a clean test for that change.
