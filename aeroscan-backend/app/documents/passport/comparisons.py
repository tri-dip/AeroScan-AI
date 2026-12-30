"""TD3 comparison rules. Normalization never changes the extracted observations."""

import re
import unicodedata as ud

from app.documents.base import PrintedFields
from app.evidence import Evidence, Status, outcome_status
from app.services.mrz_service import MRZDecodedFields


def check(name: str, status: Status, code: str) -> Evidence:
    return Evidence(f"comparison.{name}", "validation", status, "passport", code)


def summarize(fields: dict[str, Evidence]) -> Status:
    applicable = {value.status for value in fields.values()} - {Status.NOT_APPLICABLE}
    if Status.FAIL in applicable:
        return Status.FAIL
    if applicable == {Status.NOT_RUN}:
        return Status.NOT_RUN
    if applicable == {Status.PASS}:
        return Status.PASS
    return Status.INCONCLUSIVE


# ICAO Doc 9303-3 sections 4 and 6. Supported Latin variants are directional:
# an ASCII printed U is not interchangeable with UE.
_VARIANTS = {
    "Ä": ("AE", "A"), "Å": ("AA", "A"), "Ö": ("OE", "O"),
    "Ü": ("UE", "UXX", "U"), "Ñ": ("N", "NXX"),
    "Æ": ("AE",), "Œ": ("OE",), "Ø": ("OE",), "Ł": ("L",),
    "Ð": ("D",), "Đ": ("D",), "Þ": ("TH",), "ẞ": ("SS",), "ß": ("SS",),
}


def _name_parts(value: str) -> list[tuple[str, ...]] | None:
    parts: list[tuple[str, ...]] = []
    for char in ud.normalize("NFC", value):
        if char.isspace() or char in "<," or ud.category(char) == "Pd":
            if parts and parts[-1] != (" ",):
                parts.append((" ",))
        elif char == "ʼ" or ud.category(char).startswith("P"):
            continue  # Apostrophes and remaining punctuation leave no filler.
        elif char in _VARIANTS or char.upper() in _VARIANTS:
            parts.append(_VARIANTS[char if char in _VARIANTS else char.upper()])
        elif "LATIN" in ud.name(char, ""):
            base = ud.normalize("NFD", char.upper())[0]
            if not ("A" <= base <= "Z") or len(char.upper()) != 1:
                return None
            parts.append((base,))
        else:
            return None
    if parts and parts[-1] == (" ",):
        parts.pop()
    return parts


def compare_name(key: str, printed: str | None, decoded: str | None, full: bool) -> Evidence:
    target = " ".join((decoded or "").replace("<", " ").upper().split())
    if not printed or not target:
        return check(key, Status.INCONCLUSIVE, "MISSING_NAME")
    parts = _name_parts(printed)
    if not parts:
        return check(key, Status.INCONCLUSIVE, "UNSUPPORTED_NAME")

    # Track reachable offsets, never the exponential product of spellings.
    offsets = {0}
    for variants in parts:
        offsets = {
            start + len(text) for start in offsets for text in variants
            if target.startswith(text, start)
        }
        if not offsets:
            break
    if len(target) in offsets:
        return check(key, Status.PASS, "NAME_EQUIVALENT")
    if full and len(target) < sum(max(map(len, choices)) for choices in parts):
        return check(key, Status.INCONCLUSIVE, "POSSIBLE_TRUNCATION")
    if any(ord(c) > 127 and c.isalpha() and c != "ʼ" for c in printed):
        return check(key, Status.INCONCLUSIVE, "TRANSLITERATION_UNCERTAIN")
    return check(key, Status.FAIL, "NAME_DIFFERENT")


# Explicitly supported nationality codes, not issuer inference. ICAO uses D<< for Germany.
_CODES = frozenset("""
AFG ALB DZA AND AGO ATG ARG ARM AUS AUT AZE BHS BHR BGD BRB BLR BEL BLZ BEN BTN BOL
BIH BWA BRA BRN BGR BFA BDI CPV KHM CMR CAN CAF TCD CHL CHN COL COM COG COD CRI CIV
HRV CUB CYP CZE DNK DJI DMA DOM ECU EGY SLV GNQ ERI EST SWZ ETH FJI FIN FRA GAB GMB
GEO D GHA GRC GRD GTM GIN GNB GUY HTI HND HUN ISL IND IDN IRN IRQ IRL ISR ITA JAM
JPN JOR KAZ KEN KIR PRK KOR KWT KGZ LAO LVA LBN LSO LBR LBY LIE LTU LUX MDG MWI
MYS MDV MLI MLT MHL MRT MUS MEX FSM MDA MCO MNE MNG MAR MOZ MMR NAM NRU NPL NLD NZL
NIC NER NGA MKD NOR OMN PAK PLW PAN PNG PRY PER PHL POL PRT QAT ROU RUS RWA KNA LCA
VCT WSM SMR STP SAU SEN SRB SYC SLE SGP SVK SVN SLB SOM ZAF SSD ESP LKA SDN SUR SWE
CHE SYR TJK TZA THA TLS TGO TON TTO TUN TUR TKM TUV UGA UKR ARE GBR USA URY UZB
VUT VAT VEN VNM YEM ZMB ZWE PSE GBN GBO GBP GBS GBD
""".split())
_PRINTED_CODES = {
    "INDIA": "IND", "INDIAN": "IND", "GERMAN": "D", "GERMANY": "D", "DEU": "D",
    "UNITED STATES": "USA", "UNITED STATES OF AMERICA": "USA", "AMERICAN": "USA",
    "UNITED KINGDOM": "GBR", "BRITISH CITIZEN": "GBR", "BRITISH": "GBR",
    "FRENCH": "FRA", "FRANCE": "FRA", "CANADIAN": "CAN", "CANADA": "CAN",
    "AUSTRALIA": "AUS", "AUSTRALIAN": "AUS", "CHINA": "CHN", "CHINESE": "CHN",
    "JAPAN": "JPN", "JAPANESE": "JPN", "ITALIAN": "ITA", "ITALY": "ITA",
    "SPANISH": "ESP", "SPAIN": "ESP", "IRISH": "IRL", "IRELAND": "IRL",
    "NEPAL": "NPL", "NEPALESE": "NPL", "NEPALI": "NPL", "SRI LANKAN": "LKA",
    "PAKISTANI": "PAK", "BANGLADESHI": "BGD", "SINGAPOREAN": "SGP",
    "BRAZILIAN": "BRA", "MEXICAN": "MEX", "DUTCH": "NLD", "SWEDISH": "SWE",
}


def compare_nationality(printed: str | None, decoded: str | None) -> Evidence:
    label = " ".join((printed or "").upper().split())
    code = "D" if decoded == "D<<" else decoded
    if not label or not code or code == "<<<":
        return check("nationality", Status.INCONCLUSIVE, "MISSING_NATIONALITY")
    if code == "XXX" or label in {"XXX", "UNKNOWN"}:
        return check("nationality", Status.INCONCLUSIVE, "UNKNOWN_NATIONALITY")
    if label == "BRITISH" and code in {"GBN", "GBO", "GBP", "GBS", "GBD"}:
        return check("nationality", Status.INCONCLUSIVE, "UNSUPPORTED_NATIONALITY")
    viz_code = _PRINTED_CODES.get(label, label)
    if viz_code not in _CODES or code not in _CODES:
        return check("nationality", Status.INCONCLUSIVE, "UNSUPPORTED_NATIONALITY")
    return check("nationality", outcome_status(viz_code == code), "NATIONALITY_CODE")


def compare_personal_number(printed: str | None, decoded: str | None) -> Evidence:
    if not (printed or "").strip() and not decoded:
        return check("personal_number", Status.NOT_APPLICABLE, "OPTIONAL_ABSENT")
    value = re.sub(r"[\s-]", "", printed or "").upper()
    if not value or not decoded:
        return check("personal_number", Status.INCONCLUSIVE, "MISSING_PERSONAL_NUMBER")
    if not re.fullmatch(r"[A-Z0-9]{1,14}", value):
        return check("personal_number", Status.INCONCLUSIVE, "UNSUPPORTED_PERSONAL_NUMBER")
    return check("personal_number", outcome_status(value == decoded), "PERSONAL_NUMBER")


def additional_fields(viz: PrintedFields, mrz: MRZDecodedFields, full: bool) -> dict[str, Evidence]:
    return {
        "last_name": compare_name("last_name", viz.last_name, mrz["surname"], full),
        "first_name": compare_name("first_name", viz.first_name, mrz["given_names"], full),
        "nationality": compare_nationality(viz.nationality, mrz["nationality"]),
        "personal_number": compare_personal_number(viz.personal_number, mrz["personal_number"]),
    }
