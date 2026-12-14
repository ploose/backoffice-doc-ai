import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

from backoffice_doc_ai.schema import DocType
from backoffice_doc_ai.synth import COUNTS, SEED, generate
from backoffice_doc_ai.synth_invoices import de_words, en_words


def test_german_number_words() -> None:
    assert de_words(1250) == "eintausendzweihundertfünfzig"
    assert de_words(21) == "einundzwanzig"
    assert de_words(1001) == "eintausendeins"
    assert de_words(11000) == "elftausend"
    assert de_words(380) == "dreihundertachtzig"


def test_english_number_words() -> None:
    assert en_words(1250) == "one thousand two hundred fifty"
    assert en_words(21) == "twenty-one"
    assert en_words(7005) == "seven thousand five"


def test_same_seed_gives_same_data() -> None:
    a = [d.model_dump_json() for d in generate(SEED)]
    b = [d.model_dump_json() for d in generate(SEED)]
    assert a == b
    assert a != [d.model_dump_json() for d in generate(SEED + 1)]


def test_counts_and_languages() -> None:
    docs = generate(SEED)
    assert Counter(d.gold.doc_type for d in docs) == COUNTS
    assert Counter(d.gold.language for d in docs) == {"de": 72, "en": 48}
    assert len({d.gold.id for d in docs}) == 120


def test_invoice_gaps_are_labelled_null() -> None:
    inv = [d.gold for d in generate(SEED) if d.gold.doc_type == DocType.INVOICE]
    assert sum(g.due_date is None for g in inv) == 3
    assert sum(g.amount is None for g in inv) == 2
    assert sum(g.issuer is None for g in inv) == 1


def test_gold_amount_is_readable_in_text() -> None:
    """Every labelled amount appears in the text as digits, except the 'in words' invoices."""
    missing = 0
    for d in generate(SEED):
        if d.gold.amount is None:
            continue
        v = Decimal(d.gold.amount)
        whole, frac = f"{v:.2f}".split(".")
        grouped = f"{int(whole):,}"
        forms = {
            f"{grouped.replace(',', chr(39))}.{frac}",
            f"{grouped.replace(',', '.')},{frac}",
            f"{grouped}.{frac}",
            whole + ("" if frac == "00" else f".{frac}"),
        }
        if not any(re.search(rf"(?<![\d.,']){re.escape(f)}(?![\d])", d.text) for f in forms):
            missing += 1
    assert missing == 4  # the four invoices that state the amount in words only


def test_committed_file_matches_generator() -> None:
    path = Path(__file__).resolve().parent.parent / "data" / "generated.jsonl"
    expected = "".join(d.model_dump_json() + "\n" for d in generate(SEED))
    assert path.read_text(encoding="utf-8") == expected
