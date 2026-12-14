"""Replace personal data with placeholders before the text goes to a model.

Regex only. It finds data that has a fixed shape (email, phone, AHV number, IBAN, address with
postcode, birth date next to a keyword). Names are found only in a few fixed places (after a
closing phrase, after a title, in a From line). A name in the middle of a sentence is not found.
"""

import re
from collections import Counter

MONTHS = (
    r"Januar|Februar|M[aä]rz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|"
    r"January|February|March|May|June|July|October|December"
)
DATE = (
    rf"\d{{1,2}}[./]\d{{1,2}}[./]\d{{2,4}}|\d{{4}}-\d{{2}}-\d{{2}}|"
    rf"\d{{1,2}}\.? (?:{MONTHS}) \d{{4}}"
)
CITY = r"(?:St\. )?[A-ZÄÖÜ][a-zäöüéèà]+(?:[ -][A-ZÄÖÜ][a-zäöüéèà]+)?"
STREET_WORD = r"(?:strasse|str\.|weg|gasse|platz|allee|street|road|avenue|rue)"
# Words that mark a line as a company, not a person. The issuer of an invoice must stay readable.
# A company without a legal form and without one of these words would be replaced like a person.
# The damage is a missing issuer, which the pipeline hands over to a human.
COMPANY = re.compile(
    r"\b(AG|GmbH|Ltd|Limited|SA|Sàrl|Inc|LLC|KG|Co|Services|Consulting|Software|Logistik|Druck|"
    r"Print|Technik|Haustechnik|Medizintechnik|Treuhand|Translation|Reinigung|Kurier|"
    r"Kurierdienste|Cloud|Clouds|Hosting|Labor|Praxis|Apotheke)\b"
)
CLOSING = (
    r"(?:Freundliche Gr[üu]sse|Mit freundlichen Gr[üu]ssen|Best regards|Kind regards|"
    r"Regards|Thanks|Thank you|Danke)"
)
NAME_WORD = r"(?:[A-ZÄÖÜ]\.|[A-ZÄÖÜ][a-zäöüéè]+(?:-[A-ZÄÖÜ][a-zäöüéè]+)?)"
NAME_LINE = rf"{NAME_WORD}(?: {NAME_WORD}){{0,2}}"

# Order matters: IBAN and AHV before phone, so that their digit groups are not taken as a phone.
RULES: list[tuple[str, re.Pattern[str], str]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,6}(?: ?[A-Z0-9]{1,3})?\b"), "[IBAN]"),
    ("ahv", re.compile(r"\b756[. ]?\d{4}[. ]?\d{4}[. ]?\d{2}\b"), "[AHV]"),
    (
        "phone",
        re.compile(
            r"(?<![\w.,'/])(?:\+\d{2}|00\d{2}|0)[ .\-/]?\(?0?\)?\d{2}[ .\-/]?\d{3}[ .\-/]?"
            r"\d{2}[ .\-/]?\d{2}(?![\w])"
        ),
        "[PHONE]",
    ),
    (
        "address",
        re.compile(
            rf"\b[A-ZÄÖÜ][\wäöüéè.-]*{STREET_WORD}(?: [A-ZÄÖÜ][\wäöüéè]+)?"
            rf" \d+[a-z]?,? ?(?:CH-)?\d{{4}} {CITY}",
            re.IGNORECASE,
        ),
        "[ADDRESS]",
    ),
]

BIRTH = re.compile(
    rf"(?i)(geboren am|geb\.|geburtsdatum|date of birth|dob|born on)(\s*:?\s*)({DATE})"
)
TITLE_NAME = re.compile(
    r"\b(Frau|Herr|Herrn|Mr\.?|Ms\.?|Mrs\.?|Dr\.)( )([A-ZÄÖÜ][a-zäöüéè]+(?: [A-ZÄÖÜ][a-zäöüéè]+)?)"
)
FROM_NAME = re.compile(
    rf"(?im)^((?:Von|From|Gesendet von|Sent by): )({NAME_LINE})(?= *(?:<|$))"
)
SIGNATURE = re.compile(rf"(?im)^({CLOSING},?\s*\n)({NAME_LINE})[ \t]*$")




def pseudonymize(text: str) -> tuple[str, Counter[str]]:
    """Return the text with placeholders and how many items of each kind were replaced."""
    found: Counter[str] = Counter()
    for kind, pattern, placeholder in RULES:
        text, n = pattern.subn(placeholder, text)
        found[kind] += n
    text, n = BIRTH.subn(lambda m: f"{m.group(1)}{m.group(2)}[DOB]", text)
    found["birth_date"] += n
    text, n = TITLE_NAME.subn(lambda m: f"{m.group(1)}{m.group(2)}[NAME]", text)
    found["name"] += n

    def person_only(match: re.Match[str]) -> str:
        if COMPANY.search(match.group(2)):
            return match.group(0)
        found["name"] += 1
        return f"{match.group(1)}[NAME]"

    text = FROM_NAME.sub(person_only, text)
    text = SIGNATURE.sub(person_only, text)
    return text, +found
