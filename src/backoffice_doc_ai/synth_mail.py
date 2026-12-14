"""Synthetic mails: offer and partner requests, support requests, everything else."""

from __future__ import annotations

import random
from datetime import date, timedelta

from .schema import DocType, Document, Gold, Topic, Urgency
from .synth_invoices import MONTHS_DE, MONTHS_EN, spread

FIRST = ["Anna", "Marco", "Sabine", "Luca", "Petra", "Daniel", "Nadine", "Thomas", "Elena"]
LAST = ["Meier", "Keller", "Frei", "Baumann", "Roth", "Gerber", "Steiner", "Aebi", "Vogt"]
DOMAINS = ["example.ch", "example.com", "example.org"]
ORGS = {
    "de": ["die Praxis Lindenhof", "unser Labor", "die Apotheke am Platz", "unser Partnerbetrieb"],
    "en": ["our practice", "our lab", "the pharmacy", "our partner clinic"],
}

# (topic -> core sentences), support mails
SUPPORT_CORE = {
    "de": {
        Topic.APPOINTMENT: [
            "Ich möchte meinen Termin für die Videosprechstunde verschieben.",
            "Ich habe keine Bestätigung für meinen gebuchten Termin erhalten.",
            "Können Sie mir einen Termin bei einer Hautärztin vermitteln?",
        ],
        Topic.PRESCRIPTION: [
            "Mein Rezept wurde in der Apotheke nicht akzeptiert.",
            "Ich brauche eine Verlängerung meines Rezepts für die Blutdrucktabletten.",
            "Auf dem Rezept steht die falsche Dosierung.",
        ],
        Topic.ACCESS: [
            "Ich kann mich nicht mehr in mein Konto einloggen.",
            "Das Zurücksetzen des Passworts funktioniert nicht, es kommt keine Mail an.",
            "Der Code für die Zwei-Faktor-Anmeldung wird nicht akzeptiert.",
        ],
        Topic.BILLING: [
            "Auf meiner letzten Abrechnung steht eine Konsultation, die nicht stattgefunden hat.",
            "Ich wurde für dieselbe Beratung zweimal belastet.",
            "Können Sie mir bitte eine Kopie meiner Abrechnung für die Krankenkasse schicken?",
        ],
        Topic.TECHNICAL_ISSUE: [
            "Die Videoverbindung bricht während der Sprechstunde immer wieder ab.",
            "Beim Hochladen von Fotos erscheint eine Fehlermeldung.",
            "Die App stürzt direkt nach dem Start ab.",
        ],
        Topic.OTHER: [
            "Ich hätte eine allgemeine Frage zu Ihrem Angebot.",
            "Wo finde ich Ihre Datenschutzerklärung?",
            "Ich möchte eine Rückmeldung zu meinem letzten Besuch geben.",
        ],
    },
    "en": {
        Topic.APPOINTMENT: [
            "I would like to reschedule my video consultation.",
            "I never received a confirmation for the appointment I booked.",
            "Can you help me find an appointment with a dermatologist?",
        ],
        Topic.PRESCRIPTION: [
            "The pharmacy did not accept my prescription.",
            "I need a renewal of my prescription for blood pressure medication.",
            "The dosage on my prescription looks wrong.",
        ],
        Topic.ACCESS: [
            "I can no longer log in to my account.",
            "The password reset does not work, no email arrives.",
            "My two-factor code is rejected every time.",
        ],
        Topic.BILLING: [
            "My last statement lists a consultation that never took place.",
            "I was charged twice for the same consultation.",
            "Could you send me a copy of my statement for my insurer?",
        ],
        Topic.TECHNICAL_ISSUE: [
            "The video connection keeps dropping during consultations.",
            "Uploading photos fails with an error message.",
            "The app crashes right after launch.",
        ],
        Topic.OTHER: [
            "I have a general question about your service.",
            "Where can I find your privacy policy?",
            "I would like to give feedback on my last visit.",
        ],
    },
}  # fmt: skip

OFFER_CORE = {
    "de": {
        Topic.PARTNERSHIP: [
            "Wir würden gerne mit Ihnen bei der Überweisung von Patienten zusammenarbeiten.",
            "{org} interessiert sich für eine Partnerschaft mit Ihrer Plattform.",
            "Wir möchten Ihnen unser Angebot für Laboranalysen vorstellen.",
        ],
        Topic.BILLING: [
            "Bitte senden Sie uns eine Offerte für die Anbindung an Ihr Abrechnungssystem.",
            "Wir bitten um eine Preisliste für Ihre Dienstleistungen.",
        ],
        Topic.OTHER: [
            "Wir planen einen Fachanlass und suchen einen Sponsor.",
            "Können Sie uns eine Offerte für zehn Lizenzen erstellen?",
        ],
    },
    "en": {
        Topic.PARTNERSHIP: [
            "We would like to work with you on patient referrals.",
            "{org} is interested in a partnership with your platform.",
            "We would like to introduce our lab analysis services to you.",
        ],
        Topic.BILLING: [
            "Please send us a quote for connecting to your billing system.",
            "We kindly ask for a price list of your services.",
        ],
        Topic.OTHER: [
            "We are organising a conference and are looking for a sponsor.",
            "Could you prepare a quote for ten licences?",
        ],
    },
}  # fmt: skip

URGENCY = {
    "de": {
        Urgency.HIGH: [
            "Wir brauchen bis übermorgen eine Antwort, sonst verfällt unsere Reservation.",
            "Das ist bereits die zweite Mahnung, bitte melden Sie sich heute noch.",
            "Die Frist läuft am Freitag ab.",
            "Seit heute Morgen steht bei uns alles still, bitte dringend um Hilfe.",
            "Mir gehen die Medikamente morgen aus.",
        ],
        Urgency.NORMAL: [
            "Bitte geben Sie mir Bescheid, wie es weitergeht.",
            "Ich bitte um eine Rückmeldung.",
            "Danke für Ihre Unterstützung.",
        ],
        Urgency.LOW: [
            "Das eilt nicht, ich wollte es nur festhalten.",
            "Rein zur Information, Sie müssen nichts unternehmen.",
            "Es besteht keine Eile, ein Rückruf ist nicht nötig.",
        ],
    },
    "en": {
        Urgency.HIGH: [
            "We need an answer by the day after tomorrow, otherwise our reservation expires.",
            "This is already the second reminder, please get back to us today.",
            "The deadline is this Friday.",
            "Everything has been down since this morning, we urgently need help.",
            "I will run out of medication tomorrow.",
        ],
        Urgency.NORMAL: [
            "Please let me know how to proceed.",
            "I would appreciate a reply.",
            "Thank you for your help.",
        ],
        Urgency.LOW: [
            "There is no rush, I just wanted to note it.",
            "For your information only, no action needed.",
            "No hurry, and no need to call back.",
        ],
    },
}  # fmt: skip

SUBJECTS = {
    "de": {Topic.APPOINTMENT: "Termin", Topic.PRESCRIPTION: "Rezept", Topic.ACCESS: "Login",
           Topic.BILLING: "Abrechnung", Topic.TECHNICAL_ISSUE: "Technisches Problem",
           Topic.PARTNERSHIP: "Zusammenarbeit", Topic.OTHER: "Anfrage"},
    "en": {Topic.APPOINTMENT: "Appointment", Topic.PRESCRIPTION: "Prescription",
           Topic.ACCESS: "Login", Topic.BILLING: "Billing",
           Topic.TECHNICAL_ISSUE: "Technical issue", Topic.PARTNERSHIP: "Collaboration",
           Topic.OTHER: "Question"},
}  # fmt: skip

OTHER_TEMPLATES = {
    "de": [
        "Betreff: Newsletter {month}\n\nDie wichtigsten Neuigkeiten aus der Branche in Kürze.\n"
        "Lesen Sie in dieser Ausgabe, wie Praxen ihre Terminplanung vereinfachen.\n"
        "Newsletter abbestellen: Link am Ende der Mail.\n",
        "Automatische Antwort: Ich bin bis zum {date} nicht im Büro und lese meine Mails nicht.\n"
        "In dringenden Fällen wenden Sie sich bitte an das Sekretariat.\n",
        "Einladung zum Fachanlass «Digitale Gesundheit» am {date}.\n"
        "Anmeldung bis eine Woche vorher. Der Eintritt ist frei.\n",
        "Zahlungsbestätigung\n\nWir bestätigen den Eingang Ihrer Zahlung von CHF {amount}.\n"
        "Vielen Dank. Es ist nichts weiter zu tun.\n",
        "Jetzt 20 % Rabatt auf Bürobedarf!\nNur diese Woche: Papier, Toner und Ordner günstiger.\n",
        "Betreff: Initiativbewerbung\n\nGuten Tag, ich interessiere mich für eine Stelle in der "
        "Administration und lege meinen Lebenslauf bei.\nFreundliche Grüsse\n{name}\n",
    ],
    "en": [
        "Subject: Newsletter {month}\n\nThe most important industry news in brief.\n"
        "This issue explains how practices simplify their scheduling.\n"
        "Unsubscribe: link at the end of the mail.\n",
        "Automatic reply: I am out of office until {date} and will not read my mail.\n"
        "For urgent matters please contact the front desk.\n",
        "Invitation to the conference \"Digital Health\" on {date}.\n"
        "Please register one week in advance. Admission is free.\n",
        "Payment confirmation\n\nWe confirm receipt of your payment of CHF {amount}.\n"
        "Thank you. No further action is needed.\n",
        "Get 20% off office supplies!\nThis week only: paper, toner and folders for less.\n",
        "Subject: Speculative application\n\nHello, I am interested in an administrative role "
        "and attach my CV.\nKind regards\n{name}\n",
    ],
}  # fmt: skip


def person(rng: random.Random) -> tuple[str, str, str]:
    first, last = rng.choice(FIRST), rng.choice(LAST)
    email = f"{first}.{last}@{rng.choice(DOMAINS)}".lower()
    phone = f"+41 79 555 {rng.randint(10, 99)} {rng.randint(10, 99)}"
    return f"{first} {last}", email, phone


def make_request(
    rng: random.Random, lang: str, doc_type: DocType, topic: Topic, urgency: Urgency
) -> Document:
    core_table = SUPPORT_CORE if doc_type == DocType.SUPPORT else OFFER_CORE
    core = rng.choice(core_table[lang][topic]).format(org=rng.choice(ORGS[lang]))
    urg_pool = URGENCY[lang][urgency]
    if urgency == Urgency.HIGH:
        # outage and medication sentences only fit some topics
        fits_outage = topic in (Topic.ACCESS, Topic.TECHNICAL_ISSUE)
        fits_meds = topic == Topic.PRESCRIPTION
        urg_pool = urg_pool[:3] + urg_pool[3:4] * fits_outage + urg_pool[4:] * fits_meds
    name, email, phone = person(rng)
    greet = "Guten Tag" if lang == "de" else "Hello"
    bye = "Freundliche Grüsse" if lang == "de" else "Kind regards"
    lines: list[str] = []
    if rng.random() < 0.6:
        subj = "Betreff" if lang == "de" else "Subject"
        lines += [f"Von: {name} <{email}>", f"{subj}: {SUBJECTS[lang][topic]}", ""]
    lines += [f"{greet},", "", core, rng.choice(urg_pool), "", bye, name]
    if rng.random() < 0.7:
        lines += [phone, email]
    gold = Gold(id="", language=lang, doc_type=doc_type, topic=topic, urgency=urgency)
    return Document(gold=gold, text="\n".join(lines) + "\n")


def make_requests(rng: random.Random, doc_type: DocType, langs: list[str]) -> list[Document]:
    n = len(langs)
    if doc_type == DocType.SUPPORT:
        topics = spread(rng, n, list(SUPPORT_CORE["de"]))
    else:
        topics = spread(rng, n, [Topic.PARTNERSHIP] * 4 + [Topic.BILLING, Topic.OTHER])
    urgencies = spread(rng, n, [Urgency.NORMAL] * 11 + [Urgency.LOW] * 4 + [Urgency.HIGH] * 5)
    return [make_request(rng, langs[i], doc_type, topics[i], urgencies[i]) for i in range(n)]


def make_others(rng: random.Random, langs: list[str]) -> list[Document]:
    docs = []
    for lang, which in zip(langs, spread(rng, len(langs), list(range(6))), strict=True):
        months = MONTHS_DE if lang == "de" else MONTHS_EN
        when = date(2026, 1, 1) + timedelta(days=rng.randint(0, 300))
        text = OTHER_TEMPLATES[lang][which].format(
            month=months[when.month - 1],
            date=f"{when.day:02d}.{when.month:02d}.{when.year}",
            amount=f"{rng.randint(50, 900)}.{rng.randint(0, 99):02d}",
            name=person(rng)[0],
        )
        docs.append(Document(gold=Gold(id="", language=lang, doc_type=DocType.OTHER), text=text))
    return docs
