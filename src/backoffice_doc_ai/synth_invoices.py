"""Synthetic invoices. Layouts, formats and counts are fixed, see the README."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from .schema import DocType, Document, Gold

# Invoice design. Fixed on purpose, see README.
LAYOUTS = ["letter", "email", "table", "slip", "narrative"]
AMOUNT_FORMATS = ["ch", "de", "plain", "en"]  # 1'250.00 | 1.250,00 | 1250 | 1,250.00
DATE_FORMATS = ["dot", "iso", "long"]  # 31.03.2026 | 2026-03-31 | 31. März 2026
KINDS = (
    ["breakdown"] * 12 + ["down_payment"] * 4 + ["words"] * 4 + ["no_amount"] * 2
    + ["simple"] * 18
)

MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
             "September", "Oktober", "November", "Dezember"]  # fmt: skip
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December"]  # fmt: skip

ISSUERS = [
    "Alpenlicht Reinigungen AG", "Brunner Bürobedarf GmbH", "Nordwind IT Services AG",
    "Hofmatt Treuhand AG", "Seetal Druck & Medien GmbH", "Kern Haustechnik AG",
    "Rotbach Catering GmbH", "Weidmann Übersetzungen", "Pfister Kurierdienst AG",
    "Clearwater Medical Supplies Ltd", "Harbour Office Furniture Ltd", "Greenfield Consulting Ltd",
    "Brightline Telecom GmbH", "Oakridge Facility Services Ltd", "Summit Print Solutions Ltd",
    "Tannenberg Software AG", "Lindenhof Gartenbau GmbH", "Ostwind Logistik AG",
    "Bluebird Translation Services", "Marlow Legal Advisory Ltd",
]  # fmt: skip
STREETS = ["Bahnhofstrasse 12", "Industrieweg 4", "Dorfplatz 3", "Seestrasse 88", "Mühlegasse 7"]
CITIES = ["8000 Zürich", "3011 Bern", "4051 Basel", "6003 Luzern", "9000 St. Gallen"]
CUSTOMER = "Corvina Health AG"

ITEMS = {
    "de": ["Beratung", "Wartung Server", "Reinigung Büroräume", "Druck Broschüren", "Kurierfahrt",
           "Übersetzung Patienteninformation", "Software-Lizenz", "Büromaterial", "Schulung Team",
           "Support-Pauschale"],
    "en": ["Consulting", "Server maintenance", "Office cleaning", "Brochure printing",
           "Courier delivery", "Translation of patient leaflet", "Software licence",
           "Office supplies", "Team training", "Support flat fee"],
}  # fmt: skip

LABELS = {
    "de": {
        "invoice": "Rechnung", "no": "Rechnung Nr.", "date": "Datum", "subtotal": "Zwischensumme",
        "vat": "MwSt 8.1%", "total": "Total", "down": "Anzahlung", "balance": "Restbetrag",
        "amount": "Betrag", "see_quote": "gemäss Offerte", "due": "Zahlbar bis",
        "terms": "Zahlungsfrist", "terms_val": "{n} Tage netto", "greet": "Guten Tag",
        "bye": "Freundliche Grüsse", "pay_to": "Zahlbar an", "desc": "Leistung",
        "attached": "anbei erhalten Sie die Rechnung {no} vom {date}.",
        "narr": "Für unsere Leistungen ({what}) stellen wir Ihnen Folgendes in Rechnung:",
        "billing": "Buchhaltung", "to": "An", "subject": "Betreff", "from": "Von",
    },
    "en": {
        "invoice": "Invoice", "no": "Invoice no.", "date": "Date", "subtotal": "Subtotal",
        "vat": "VAT 8.1%", "total": "Total", "down": "Down payment", "balance": "Balance due",
        "amount": "Amount", "see_quote": "as per quote", "due": "Due date",
        "terms": "Payment terms", "terms_val": "net {n} days", "greet": "Hello",
        "bye": "Kind regards", "pay_to": "Payable to", "desc": "Service",
        "attached": "please find attached invoice {no} dated {date}.",
        "narr": "For our services ({what}) we are invoicing you as follows:",
        "billing": "Accounts", "to": "To", "subject": "Subject", "from": "From",
    },
}  # fmt: skip


@dataclass
class Invoice:
    lang: str
    kind: str
    layout: str
    amount_fmt: str
    date_fmt: str
    issuer: str | None
    currency: str | None
    number: str
    inv_date: date
    due_mode: str  # date | rule | missing
    due_days: int
    items: list[tuple[str, Decimal]]
    iban: str
    street: str
    city: str
    subtotal: Decimal
    vat: Decimal
    total: Decimal
    down: Decimal
    balance: Decimal
    gold_currency: str | None


def spread[T](rng: random.Random, n: int, options: list[T]) -> list[T]:
    """n items with every option about equally often, in random order."""
    full = options * math.ceil(n / len(options))
    rng.shuffle(full)
    return full[:n]


def de_words(n: int) -> str:
    ones = ["null", "ein", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun",
            "zehn", "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn",
            "achtzehn", "neunzehn"]  # fmt: skip
    tens = ["", "", "zwanzig", "dreissig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig",
            "neunzig"]  # fmt: skip

    def below_100(k: int) -> str:
        if k < 20:
            return ones[k]
        return tens[k // 10] if k % 10 == 0 else f"{ones[k % 10]}und{tens[k // 10]}"

    def below_1000(k: int) -> str:
        h, r = divmod(k, 100)
        return (f"{ones[h]}hundert" if h else "") + (below_100(r) if r else "")

    th, r = divmod(n, 1000)
    s = (below_1000(th) + "tausend" if th else "") + (below_1000(r) if r else "")
    return s + "s" if n % 100 == 1 else s


def en_words(n: int) -> str:
    ones = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
            "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
            "eighteen", "nineteen"]  # fmt: skip
    tens = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
    if n < 20:
        return ones[n]
    if n < 100:
        return tens[n // 10] + (f"-{ones[n % 10]}" if n % 10 else "")
    if n < 1000:
        return f"{ones[n // 100]} hundred" + (f" {en_words(n % 100)}" if n % 100 else "")
    return f"{en_words(n // 1000)} thousand" + (f" {en_words(n % 1000)}" if n % 1000 else "")


def money(v: Decimal, inv: Invoice) -> str:
    q = v.quantize(Decimal("0.01"), ROUND_HALF_UP)
    whole, frac = f"{q:.2f}".split(".")
    grouped = f"{int(whole):,}"
    fmt = inv.amount_fmt
    if fmt == "ch":
        s = f"{grouped.replace(',', chr(39))}.{frac}"
    elif fmt == "de":
        s = f"{grouped.replace(',', '.')},{frac}"
    elif fmt == "en":
        s = f"{grouped}.{frac}"
    else:
        s = whole + ("" if frac == "00" else f".{frac}")
    cur = inv.currency
    if cur is None:
        return s
    if fmt == "de":
        return f"{s} {'€' if cur == 'EUR' else cur}"
    if fmt == "en" and cur == "EUR":
        return f"€{s}"
    return f"{cur} {s}"


def fmt_date(d: date, style: str, lang: str) -> str:
    if style == "dot":
        return f"{d.day:02d}.{d.month:02d}.{d.year}"
    if style == "iso":
        return d.isoformat()
    if lang == "de":
        return f"{d.day}. {MONTHS_DE[d.month - 1]} {d.year}"
    return f"{MONTHS_EN[d.month - 1]} {d.day}, {d.year}"


def amount_words(inv: Invoice) -> str:
    n = int(inv.total)
    if inv.lang == "de":
        return f"{de_words(n)} {'Franken' if inv.gold_currency == 'CHF' else 'Euro'}"
    return f"{en_words(n)} {'Swiss francs' if inv.gold_currency == 'CHF' else 'euros'}"


def amount_lines(inv: Invoice) -> list[tuple[str, str]]:
    t = LABELS[inv.lang]
    if inv.kind == "no_amount":
        return [(t["amount"], t["see_quote"])]
    if inv.kind == "words":
        return [(t["total"], amount_words(inv))]
    lines: list[tuple[str, str]] = []
    if inv.kind == "breakdown":
        lines += [(t["subtotal"], money(inv.subtotal, inv)), (t["vat"], money(inv.vat, inv))]
    lines.append((t["total"], money(inv.total, inv)))
    if inv.kind == "down_payment":
        lines += [(t["down"], money(inv.down, inv)), (t["balance"], money(inv.balance, inv))]
    return lines


def due_line(inv: Invoice) -> str | None:
    t = LABELS[inv.lang]
    if inv.due_mode == "date":
        due = inv.inv_date + timedelta(days=inv.due_days)
        return f"{t['due']}: {fmt_date(due, inv.date_fmt, inv.lang)}"
    if inv.due_mode == "rule":
        return f"{t['terms']}: {t['terms_val'].format(n=inv.due_days)}"
    return None


def item_lines(inv: Invoice) -> list[tuple[str, str]]:
    return [(d, money(p, inv)) for d, p in inv.items]


def layout_letter(inv: Invoice) -> str:
    t = LABELS[inv.lang]
    out = [inv.issuer or "", f"{inv.street}, {inv.city}" if inv.issuer else "", ""]
    d = fmt_date(inv.inv_date, inv.date_fmt, inv.lang)
    out += [f"{t['no']} {inv.number}", f"{t['date']}: {d}"]
    out += ["", CUSTOMER, ""]
    out += [f"  {d:<36}{p}" for d, p in item_lines(inv)]
    out += ["  " + "-" * 50] + [f"  {k}: {v}" for k, v in amount_lines(inv)] + [""]
    due = due_line(inv)
    out += [due] if due else []
    out += ["", t["bye"], inv.issuer or ""]
    return "\n".join(out).strip() + "\n"


def layout_email(inv: Invoice) -> str:
    t = LABELS[inv.lang]
    sender = inv.issuer or t["billing"]
    d = fmt_date(inv.inv_date, inv.date_fmt, inv.lang)
    amounts = "; ".join(f"{k}: {v}" for k, v in amount_lines(inv))
    due = due_line(inv)
    body = [
        f"{t['from']}: {sender} <billing@example.ch>",
        f"{t['to']}: accounting@corvina.example",
        f"{t['subject']}: {t['invoice']} {inv.number}",
        "",
        f"{t['greet']},",
        "",
        t["attached"].format(no=inv.number, date=d),
        f"{amounts}.",
    ]
    if due:
        body.append(f"{due}.")
    body += ["", t["bye"], sender]
    return "\n".join(body) + "\n"


def layout_table(inv: Invoice) -> str:
    t = LABELS[inv.lang]
    d = fmt_date(inv.inv_date, inv.date_fmt, inv.lang)
    head = f"{(inv.issuer or '').upper()} | {t['invoice'].upper()} {inv.number} | {d}"
    out = [head.strip(" |"), "Pos | " + t["desc"] + " | " + t["amount"]]
    out += [f"{i} | {desc} | {p}" for i, (desc, p) in enumerate(item_lines(inv), 1)]
    out += [f"   | {k} | {v}" for k, v in amount_lines(inv)]
    due = due_line(inv)
    out += [due] if due else []
    return "\n".join(out) + "\n"


def layout_slip(inv: Invoice) -> str:
    t = LABELS[inv.lang]
    d = fmt_date(inv.inv_date, inv.date_fmt, inv.lang)
    out = [f"{t['invoice']} {inv.number}", f"{t['date']}: {d}"]
    out += [f"{t['desc']}: {inv.items[0][0]}", ""]
    out += ["--- " + ("Zahlteil" if inv.lang == "de" else "Payment part") + " ---"]
    out += [f"{t['pay_to']}: {inv.iban}"]
    out += [inv.issuer] if inv.issuer else []
    out += [f"{k}: {v}" for k, v in amount_lines(inv)]
    due = due_line(inv)
    out += [due] if due else []
    return "\n".join(out) + "\n"


def layout_narrative(inv: Invoice) -> str:
    t = LABELS[inv.lang]
    d = fmt_date(inv.inv_date, inv.date_fmt, inv.lang)
    what = ", ".join(desc for desc, _ in inv.items)
    sal = "Sehr geehrte Damen und Herren" if inv.lang == "de" else "Dear Sir or Madam"
    out = [f"{inv.issuer + ', ' if inv.issuer else ''}{inv.city}, {d}", "", f"{sal},", ""]
    out += [t["narr"].format(what=what)]
    out += [f"{k}: {v}" for k, v in amount_lines(inv)]
    due = due_line(inv)
    out += [due] if due else []
    out += ["", f"{t['invoice']} {inv.number}", "", t["bye"], inv.issuer or ""]
    return "\n".join(out).strip() + "\n"


RENDER = {
    "letter": layout_letter, "email": layout_email, "table": layout_table,
    "slip": layout_slip, "narrative": layout_narrative,
}  # fmt: skip


def make_invoices(rng: random.Random, langs: list[str]) -> list[Document]:
    n = len(langs)
    kinds = spread(rng, n, KINDS)
    layouts = spread(rng, n, LAYOUTS)
    fmts = spread(rng, n, AMOUNT_FORMATS)
    dfmts = spread(rng, n, DATE_FORMATS)
    order = list(range(n))
    rng.shuffle(order)
    used: set[int] = set()

    def take(count: int, amount_shown: bool = False) -> set[int]:
        picked = [
            i for i in order
            if i not in used and (not amount_shown or kinds[i] in ("simple", "breakdown"))
        ]
        chosen = set(picked[:count])
        used.update(chosen)
        return chosen

    due_missing = take(3)
    currency_missing = take(1, amount_shown=True)
    issuer_missing = take(1)
    due_rule = take(6)

    docs: list[Document] = []
    for i in range(n):
        kind = kinds[i]
        cents = kind != "words"
        items = [
            (d, item_price(rng, cents)) for d in rng.sample(ITEMS[langs[i]], rng.randint(2, 4))
        ]
        subtotal = sum((p for _, p in items), Decimal(0))
        vat = (subtotal * Decimal("0.081")).quantize(Decimal("0.01"), ROUND_HALF_UP)
        total = subtotal + vat if kind == "breakdown" else subtotal
        down = (total * rng.choice([30, 40, 50]) / 100).quantize(Decimal("0.01"), ROUND_HALF_UP)
        gold_cur = "CHF" if rng.random() < 0.75 else "EUR"
        no_amount = kind == "no_amount"
        inv = Invoice(
            lang=langs[i], kind=kind, layout=layouts[i], amount_fmt=fmts[i], date_fmt=dfmts[i],
            issuer=None if i in issuer_missing else rng.choice(ISSUERS),
            currency=None if (i in currency_missing or no_amount) else gold_cur,
            number=f"{rng.randint(2025, 2026)}-{rng.randint(100, 9999)}",
            inv_date=date(2025, 9, 1) + timedelta(days=rng.randint(0, 300)),
            due_mode="missing" if i in due_missing else "rule" if i in due_rule else "date",
            due_days=rng.choice([14, 20, 30, 45]), items=items, iban=fake_iban(rng),
            street=rng.choice(STREETS), city=rng.choice(CITIES), subtotal=subtotal, vat=vat,
            total=total, down=down, balance=total - down, gold_currency=gold_cur,
        )  # fmt: skip
        paid = inv.balance if kind == "down_payment" else inv.total
        due = inv.inv_date + timedelta(days=inv.due_days) if inv.due_mode != "missing" else None
        gold = Gold(
            id="", language=inv.lang, doc_type=DocType.INVOICE, issuer=inv.issuer,
            amount=None if no_amount else f"{paid:.2f}", currency=inv.currency,
            due_date=due.isoformat() if due else None,
        )  # fmt: skip
        docs.append(Document(gold=gold, text=RENDER[inv.layout](inv)))
    return docs


def item_price(rng: random.Random, with_cents: bool) -> Decimal:
    price = Decimal(rng.randint(40, 3000))
    if with_cents and rng.random() < 0.5:
        price += Decimal(rng.randint(0, 99)) / 100
    return price


def fake_iban(rng: random.Random) -> str:
    digits = "".join(str(rng.randint(0, 9)) for _ in range(17))
    return f"CH{digits[:2]} {digits[2:6]} {digits[6:10]} {digits[10:14]} {digits[14:]}"
