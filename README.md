# backoffice-doc-ai

[![CI](https://github.com/ploose/backoffice-doc-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/ploose/backoffice-doc-ai/actions/workflows/ci.yml)

A small, fully reproducible study of one back-office task: sorting incoming documents into
invoice, partner offer, support request and other, reading the fields that matter, and handing
the document to a person whenever the system is not sure. Every document in this repository is
invented.

It compares four ways of doing the job on the same data: hand-written rules, a TF-IDF classifier,
a local language model (`qwen2.5:14b` via Ollama) and a cloud model (`gemini-3.5-flash-lite`,
free tier). The point is not which model wins. It is what each approach gets wrong, and what a
person has to look at.

## One case, four answers

Case h05 of the hard set (`data/hard/case_05.txt`): an invoice with a subtotal and a VAT rate but
no total. The amount to pay is not stated, so the right result is no amount and a handover to a
person.

```
Brightdesk Software Ltd.
Invoice 88213
Invoice date: 15 January 2026

Team licence (10 seats), annual     CHF 1,000.00
Support add-on                       CHF   200.00
Subtotal                             CHF 1,200.00
VAT 7.7%

Payment terms: net 30 days from invoice date.
```

Gold label: type `invoice`, amount none, currency CHF, due date 2026-02-14.

| System | Type | Amount | Due date | Handed to a person | Verdict |
|---|---|---|---|---|---|
| Rules | invoice | none | none | yes | right: handed to a person |
| Qwen 2.5 14B | invoice | none | none | yes | right: handed to a person |
| Gemini 3.5 Flash Lite | invoice | 1200.00 | 2026-02-14 | no | wrong, not handed to a person |
| TF-IDF | invoice | not read | not read | not available | right (type only) |

The cloud model is ahead on the hard set overall, and here it is the only system that read the due
date (15 January plus 30 days). It also took the subtotal as the amount to pay, and nothing told a
person to look. The rules and Qwen read neither the amount nor the due date and handed the document
over, which is the right result for this case. The amount check does not catch the cloud model's
answer, because 1,200.00 appears in the text. One case chosen because the systems differ; it is
not a typical one. The table is the output of `uv run python scripts/show_case.py h05`. The model
answers come from `results/raw/`. The rules and TF-IDF answers are computed again by the script,
and TF-IDF reads the type only.

## Results

Two test sets. The **generated** set has 120 documents from a seeded generator (the rules were
written knowing its templates). The **hard** set has 30 hand-written cases that were held out while the baselines were built. An expectation was written down before the baselines ran
(`results/expectation_hard_set.md`) and another before the first model run
(`results/expectation_hard.md`). Prompt version v2 for both models, one run each.
"Strict" counts an invalid model answer as wrong and as a handover; "lenient" in brackets drops
fields that do not belong to the type instead of rejecting the answer.

**Generated documents (n = 120)**

| | Rules | Qwen 2.5 14B (local) | Gemini 3.5 Flash Lite (cloud) |
|---|---|---|---|
| Document type correct | 120 | 116 (strict), 119 (lenient) | 119 |
| Topic correct, of 65 requests | 65 | 54 (57) | 54 |
| Urgency correct, of 65 requests | 65 | 61 (64) | 64 |
| Invoices passed on without a person and fully correct, of 40 | 29 | 17, **15 with the amount check** | 33, **29 with the amount check** |
| Invoices passed on with a wrong value or type | 0 | 2, **0 with the check** | 0, **0 with the check** |
| Documents handed to a person, of 120 | 11 | 24 | 7 |

**Hard cases (n = 30)**

| | Rules | TF-IDF | Qwen 2.5 14B (local) | Gemini 3.5 Flash Lite (cloud) |
|---|---|---|---|---|
| Document type correct | 21 | 19 | 23 (strict), 26 (lenient) | **28** |
| Topic correct, of 15 requests | 5 | – | 7 (9) | **11** |
| Urgency correct, of 15 requests | 6 | – | 7 (8) | **13** |
| Invoices passed on without a person and fully correct, of 11 | 2 | – | 3 | **6** |
| Invoices passed on with a wrong value or type | 0 | – | 2 (2 with the check) | 3, **2 with the check** |
| Documents handed to a person, of 30 | 20 | – | 11 | 5 (6 with the check) |

![Results on the 30 hard cases: document type, topic, urgency, and invoices passed on without a person and fully correct, for the rules, TF-IDF, Qwen and Gemini](docs/hard_results.png)

The chart shows the hard-case counts from the table above. It is drawn by `scripts/make_chart.py`
from the files in `results/`. TF-IDF reads the type only.

Six of the hard cases have disputed labels. The counts without them are in
[Disputed labels](#disputed-labels). The two known gaps of the prompt are in
[Known limits of prompt v2](#known-limits-of-prompt-v2).

**What the numbers say**

- Expectation against outcome (written before the model runs): type 25 to 27 for Gemini, got 28;
  21 to 24 for Qwen, got 23 strict. Topic and urgency 10 to 12 of 15: Gemini got 11 and 13, Qwen
  7 and 7, clearly below. At most one wrong amount passed without a person per model: met by
  Qwen (1), not by Gemini without the amount check (2 wrong amounts, 1 with the check).
- The rules are perfect on data written for them and drop to 21 of 30 on cases they have not seen.
  That gap is why the hard set exists.
- The cloud model is clearly ahead on the hard cases for type, topic and urgency, and it read
  every amount on the generated documents without a single wrong value. On the hard cases it
  still passed on two invoices without a person looking: a subtotal read as the amount (h05) and an
  invoice with a down payment read as `other` (h06).
- The local model is weaker on topic and urgency, and only a little ahead of the rules on the type
  of the hard cases. It needed prompt v2 to be usable: with v1, 27 of 120 answers were invalid, with
  v2 it is 4 (`results/ollama_generated_v1.json`). What it offers is that no document leaves
  the machine, at no cost per document.
- The amount check keeps a number only if it appears in the document text. It removed the two
  silent wrong amounts of the local model on the generated data, and one amount that Gemini
  invented on the hard cases. On the generated data the price is 2 (local) or 4 (cloud) correct
  answers, all of them amounts written in words, which now go to a person. It does not catch a number that is in the text but is the
  wrong one (the first line item, a subtotal). For that, a person has to look.
- Every run has one pass over 30 or 120 documents, with 11 or 40 invoices. Differences of one or
  two documents are within what a different run could change. The numbers describe this run of
  these two models on this day. They are not a ranking of cloud against local models.

Raw answers, prompts and dates are in `results/raw/`. The summaries are in
`results/ollama_*.json`, `results/gemini_*.json` and `results/grounding_effect_v2*.json`.

## Run it

Python 3.12 and [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run pytest
uv run python scripts/generate_data.py
uv run python scripts/run_baseline.py
uv run python scripts/run_baseline_hard.py
uv run python scripts/run_llm.py --provider ollama --data generated
uv run python scripts/run_llm.py --provider gemini --data generated --min-interval 6
uv run python scripts/compare_grounding.py
```

The Gemini run needs `GEMINI_API_KEY` in a `.env` file (see `.env.example`); the Ollama run needs a
running Ollama with `qwen2.5:14b` pulled. The saved raw answers in `results/raw/` can be scored
again without calling a model: `scripts/run_llm.py --provider ollama --score-only <file>`.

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

## Baseline results

Rules: keyword lists and regular expressions, written by hand. They were written knowing the
generator templates, which is why they are perfect on the generated data. The hard cases show what
that is worth. TF-IDF with logistic regression predicts the document type only and was trained on the
generated data (for the generated column: 5-fold cross-validation).

| | Generated, n=120 | Hard, n=30 |
|---|---|---|
| Rules, document type correct | 120 of 120 | 21 of 30 |
| Rules, invoice issuer / currency / due date correct | 40 / 40 / 40 of 40 | 9 / 10 / 8 of 11 |
| Rules, invoice amount, real amounts read correctly | 34 of 38 | **5 of 7** |
| Rules, invoice amount, gold null and null predicted | 2 | 4 |
| Rules, wrong amount value without handover | 0 | 0 |
| Rules, invoices processed without a human | 29 of 40 (all fully correct) | 2 of 11 (both correct) |
| Rules, topic correct (requests only) | 65 of 65 | 5 of 15 |
| Rules, urgency correct (requests only) | 65 of 65 | 6 of 15 |
| Rules, documents handed to a human | 11 of 120 | 20 of 30 |
| TF-IDF, document type correct | per class F1 0.93 / 0.73 / 0.78 / 0.50 | 19 of 30 |

The four class F1 values for TF-IDF on the generated data are invoice, offer_partner, support, other.
On the hard cases it finds invoices (recall 11 of 11, precision 0.55) and support (F1 0.89), and gets
none of the 6 offer_partner and none of the 4 other cases.

The invoice amount is reported as "5 of 7 real amounts" because the plain count (9 of 11) also
counts four invoices where the label is null and the rules output null. The two wrong amounts on
the hard cases are both missing values, not wrong numbers.

Urgency on the hard cases was 5 of 15 in the first run (`results/baseline_hard_before_h14.json`),
6 of 15 after the h14 relabel (`results/baseline_hard_after_h14.json`) and is still 6 of 15 after the
h18 relabel (`results/baseline_hard.json`). The rules did not change, the labels did. The h18
relabel moved no total, because the rules take that mail for type `other` and give no urgency.
Nothing else moved. Both relabels followed the error review, see `data/hard/README.md`.

### Disputed labels

Six hard cases are marked "label disputed". They are kept as they are and counted as errors
wherever a prediction differs. No label was changed after the model runs.

Four were marked before any model ran, because a reasonable person could disagree with the label:

- h12: a truncated partnership proposal labelled `low`, although nothing in the visible text says so.
- h15: a forwarded invitation to exhibit at a trade fair, with a fee and a deadline, is
  `offer_partner`. In the generator, event invitations are `other`. The two sources disagree.
- h27: "please call me back" with no content is `support`. Nothing in the text points to support.
- h28: an address change that says "for information only" and also "please use it from now on" is
  `support`. The generator would call this `other`.

Two were added after the model runs, because both models give the same answer and it differs
from the label. This is a selection made after looking at results, so it is stated here:

- h17: "I cannot download my prescription, the PDF button does nothing" is `technical_issue`. Both
  models answer `prescription`. The topic list has no rule for whose topic wins when the subject is
  a prescription and the fault is technical.
- h20: a quote for a dedicated server is `offer_partner` with topic `other`. Both models answer
  `partnership`. The topic list has no entry for a quote.

How the counts change when these cases are left out (prompt v2, counted from the raw answers in
`results/raw/`; type, topic and urgency are not touched by the grounding check):

| | all 30 | without the first four (n = 26) | without all six (n = 24) |
|---|---|---|---|
| Qwen, type correct, strict / lenient | 23 / 26 | 22 / 24 | 21 / 22 |
| Qwen, topic correct, strict / lenient | 7 / 9 of 15 | 6 / 7 of 11 | 6 / 7 of 9 |
| Qwen, urgency correct, strict / lenient | 7 / 8 of 15 | 7 / 8 of 11 | 6 / 7 of 9 |
| Gemini, type correct | 28 | 25 | 23 |
| Gemini, topic correct | 11 of 15 | 9 of 11 | 9 of 9 |
| Gemini, urgency correct | 13 of 15 | 11 of 11 | 9 of 9 |

The small denominators are the point: with 9 requests left, one case is 11 percentage points.
Leaving cases out also leaves out hard ones, so the right-hand column is not "the" accuracy.

### Known limits of prompt v2

Two gaps in the prompt were found through the hard cases. Prompt v2 stays as it is, because a
change made now would no longer be tested on unseen cases.

- h05: an invoice with a subtotal and a VAT rate but no total. Gemini returned the subtotal
  (1200.00) as the amount. The gold amount is `null`. The prompt covers "subtotal, VAT and total"
  but not "subtotal without a total". The grounding check does not catch it, because the number
  is in the text.
- h06: a document that mentions a down payment of CHF 2'000.00 and says the remainder will be
  invoiced after delivery. Gemini answered `other` without a handover. The gold label is `invoice`.
  The prompt defines an invoice as a bill "with an amount to pay", and this text states none.

The grounding check has a third limit, shown by h04 for Qwen: the first line item (420.00) was
returned as the amount of an invoice with no total. The number is in the text, so the check keeps it.

## Models and cost

| | Cloud | Local |
|---|---|---|
| Model | `gemini-3.5-flash-lite`, checked 2026-12-14 | `qwen2.5:14b` via Ollama, default quantisation (Q4_K_M), RTX 5080 with 16 GB |
| Cost | 0, free tier | 0 per document, own hardware |
| Settings | temperature 0, seed 42, thinking level `low` | temperature 0, seed 42 |
| Limits | 15 RPM, 250K TPM, 500 RPD, read from the AI Studio dashboard on 2026-12-14 (the public docs do not list them). The run waited 6 s between requests. | none |

The cloud column is Gemini, and it is the only cloud model in this project: one free model,
no paid one.

Rate limit responses are retried with waits of 20 to 300 s. A used-up daily quota stops the run at
once, and every answer saved so far is kept.

For `gemini-3.5-flash-lite`, `temperature: 0` was accepted without an error (one probe request on
2026-12-14). Whether it changes the output was not tested. Google's docs say that Gemini 3.6 and later
ignore `temperature`, `top_p` and `top_k`, and that a value may cause an error in a future release.
That statement is about other models, but it is a reason to treat temperature 0 as a setting that can
stop working, and to keep the seed.

`gemini-3.8-flash` was not used: the same dashboard shows 5 RPM and 20 RPD for it, too few for 120
documents.

The cloud column is a snapshot of one model on one day, from a different model family than the
local one. Model names, free-tier terms and limits change. The numbers say how this model behaved in
this run. They do not rank cloud against local models in general.

On the free tier, Google may use the content that is sent to improve its products. Only the
synthetic documents of this repository are sent. Real documents must not be used with this setup.
Whether a project is on the free tier is decided by the Google Cloud project (a linked billing
account makes it paid), not by the key. This project has no billing account, so a request cannot be
charged.

Prompt versions are in `src/backoffice_doc_ai/prompt.py`. `v2` differs from `v1` in one added
prompt sentence (no placeholders or explanations in a field) and in patterns for `amount` and
`due_date` in the response schema. The `v1` results are kept as the before state. Every raw answer
is kept in `results/raw/`, with the prompt, the schema, the model name and the date in the first
line of each file.

## Regression test

`tests/test_regression.py` replays recorded answers of the local model (`qwen2.5:14b`), so CI
needs no model and no API key. It has two groups, named separately:

- **40 fixed documents** from the generated data, drawn with seed 42: 10 per type. Of the 10
  invoices, 3 are plain, 3 have a subtotal and VAT, 2 have a down payment, 1 has the amount in
  words and 1 has no amount (sorted by text pattern, so the split is rough). The test requires
  that no wrong amount or currency passes without a handover, with the grounding check on, and that
  at least 3 of the 10 invoices are read correctly without a handover. The recorded run reads 4.
- **2 known failures**, g081 and g092. They are not a sample: they were picked because Qwen
  returned a wrong amount for them without a handover. One test checks that the recorded answers
  are still wrong without the grounding check, another that the check hands both over.

What it protects: the code of the grounding check and the code that scores the answers. Switching
the check off in `ground()` turns four tests red (three in `tests/test_grounding.py` and the
known-failure test). The 40-document sample stays green in that case, because it contains no
document that fails.

Changing the prompt: the test compares the recorded system prompt, user template and schema with
the current ones. If they differ, it fails and asks for a new recording with
`scripts/record_regression.py` (needs Ollama, about a minute). After re-recording, the test fails
only if the new answers break the two conditions above. It does not judge whether the new prompt
is better, and it says nothing about other models or about the hard cases.

## Pseudonymisation

`src/backoffice_doc_ai/pseudonymize.py` is a separate module with its own tests and its own
measurement (`scripts/measure_pii.py`, `results/pseudonymization.json`). It is not part of the
model runs. Every run in this repository sent the original text of the invented documents to the
models, with their invented email addresses and phone numbers.

It replaces email addresses, phone numbers, AHV numbers, IBANs, street addresses with a postcode,
birth dates that follow a keyword ("geboren am", "date of birth") and names in three places: after
a closing phrase, after a title, and in a From line. Amounts, due dates and the issuer stay,
because the extraction needs them.

Two measurements:

- On the 120 generated documents, 91 are changed. The frozen rules read the same fields from all
  120 after the replacement (120 of 120 identical predictions).
- 38 invented snippets were appended to the generated documents. 30 were removed and 8 were not:

| | removed |
|---|---|
| email | 2 of 3 |
| phone | 7 of 8 |
| AHV number | 3 of 3 |
| IBAN | 3 of 4 |
| birth date | 4 of 6 |
| address | 3 of 5 |
| name | 8 of 9 |

Not removed: an email written as "anna dot muster at example dot ch", a phone number spelled out
in words, an IBAN in lower case, a birth date without a keyword ("Patientin (*03.03.1985)"), "Jahrgang
1985", a French street address, a street address inside a sentence, and a name inside a sentence
("Mein Name ist Anna Muster."). A birth date without a keyword stays on purpose: it cannot be told
apart from a due date, and the due date has to stay readable.

The snippets were written together with the regular expressions, so they show which spellings are
covered, not how much personal data gets through in real mail. Names are found only in the three
places above. A company without a legal form and without one of the words in the stop list in the
module would be replaced like a person. The effect is a missing issuer, which the pipeline hands
over to a person.

## With real documents

Four things I would settle before this touched real mail:

1. **Where the data may go.** Decide this before choosing a model. Run everything locally, or use a
   cloud model only after pseudonymisation, or use a provider with Swiss data hosting and a
   processing agreement. Clarify the legal side (roles, professional secrecy, consent) before a
   single real document is used. The pseudonymisation module here is a starting point and not a
   guarantee: 8 of the 38 test snippets got through.
2. **Measure on real labels.** Let the people who know the inbox label a small test set. Work out
   the error classes again from real mistakes, set the point at which a person looks according to
   what a mistake costs, and test the two known prompt gaps (a subtotal without a total, a down
   payment) on real examples.
3. **Watch it while it runs.** Follow the share of documents handed to a person, check a random
   sample of the automatically handled ones by hand every week, and look for new formats, senders
   and languages, and for model or price changes that move the results.
4. **Keep some decisions with a person.** No payment is released automatically, medical urgency is
   never decided by the system alone, high amounts always go to a person, and the system writes to
   no customer. It sorts and reads.
