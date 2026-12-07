"""PKD helpers: normalisation, division → section mapping, unification to PKD 2025.

Analyses use PKD 2025 (NACE Rev. 2.1) as the common classification: PKD 2007 codes are mapped with
the official GUS interpretive 1:1 key (src/transform/pkd_key.py, docs/pkd_mapping.md) — the same key
GUS uses to reclassify businesses automatically from 2027-01-01.

PKD 2025 sections differ from PKD 2007: J was split into J (58–60) + K (61–63), letters shift by one
from K onwards (K→L, L→M, …, U→V), and division 45 no longer exists (vehicle trade moved to 46/47,
repair to 95). Source: GUS, "Polska Klasyfikacja Działalności PKD 2025" (KlasyfikacjaPKD2025.pdf).
"""
from __future__ import annotations

import re
from functools import lru_cache

# PKD 2007 sections by 2-digit division.
_PKD2007_SECTIONS: list[tuple[str, int, int]] = [
    ("A", 1, 3), ("B", 5, 9), ("C", 10, 33), ("D", 35, 35), ("E", 36, 39), ("F", 41, 43),
    ("G", 45, 47), ("H", 49, 53), ("I", 55, 56), ("J", 58, 63), ("K", 64, 66), ("L", 68, 68),
    ("M", 69, 75), ("N", 77, 82), ("O", 84, 84), ("P", 85, 85), ("Q", 86, 88), ("R", 90, 93),
    ("S", 94, 96), ("T", 97, 98), ("U", 99, 99),
]

PKD2007_SECTION_NAMES_EN = {
    "A": "Agriculture, forestry & fishing",
    "B": "Mining",
    "C": "Manufacturing",
    "D": "Energy supply",
    "E": "Water & waste",
    "F": "Construction",
    "G": "Trade & car repair",
    "H": "Transport & storage",
    "I": "Accommodation & food",
    "J": "Information & communication",
    "K": "Finance & insurance",
    "L": "Real estate",
    "M": "Professional & technical",
    "N": "Administrative & support",
    "O": "Public administration",
    "P": "Education",
    "Q": "Health & social work",
    "R": "Arts & recreation",
    "S": "Other services",
    "T": "Households as employers",
    "U": "Extraterritorial orgs",
}

# Short English labels for PKD 2007 / NACE Rev. 2 divisions (for charts).
PKD2007_DIVISION_NAMES_EN = {
    "01": "Crop & animal production", "02": "Forestry", "03": "Fishing",
    "05": "Coal mining", "06": "Oil & gas extraction", "07": "Metal ore mining", "08": "Other mining",
    "09": "Mining support",
    "10": "Food manufacturing", "11": "Beverages", "12": "Tobacco", "13": "Textiles", "14": "Clothing",
    "15": "Leather goods", "16": "Wood products", "17": "Paper", "18": "Printing",
    "19": "Coke & refined petroleum", "20": "Chemicals", "21": "Pharmaceuticals", "22": "Rubber & plastics",
    "23": "Non-metallic minerals", "24": "Basic metals", "25": "Metal products", "26": "Electronics",
    "27": "Electrical equipment", "28": "Machinery", "29": "Motor vehicles", "30": "Other transport equipment",
    "31": "Furniture", "32": "Other manufacturing", "33": "Machinery repair & installation",
    "35": "Energy supply", "36": "Water supply", "37": "Sewerage", "38": "Waste management", "39": "Remediation",
    "41": "Building construction", "42": "Civil engineering", "43": "Specialised construction",
    "45": "Car sales & repair", "46": "Wholesale trade", "47": "Retail trade",
    "49": "Land transport", "50": "Water transport", "51": "Air transport", "52": "Warehousing & logistics",
    "53": "Postal & courier",
    "55": "Accommodation", "56": "Food & beverage service",
    "58": "Publishing", "59": "Film, video & music", "60": "Broadcasting", "61": "Telecommunications",
    "62": "IT services & programming", "63": "Information services",
    "64": "Financial services", "65": "Insurance", "66": "Finance & insurance auxiliaries",
    "68": "Real estate",
    "69": "Legal & accounting", "70": "Management consulting", "71": "Architecture & engineering",
    "72": "Scientific R&D", "73": "Advertising & market research", "74": "Other professional services",
    "75": "Veterinary",
    "77": "Rental & leasing", "78": "Employment agencies", "79": "Travel agencies",
    "80": "Security & investigation", "81": "Building services & cleaning", "82": "Office & business support",
    "84": "Public administration", "85": "Education",
    "86": "Health care", "87": "Residential care", "88": "Social work",
    "90": "Creative & arts", "91": "Libraries & museums", "92": "Gambling", "93": "Sports & recreation",
    "94": "Membership organisations", "95": "Repair of computers & household goods", "96": "Personal services",
    "97": "Households as employers", "98": "Households' own production", "99": "Extraterritorial orgs",
}

_CODE_RE = re.compile(r"^(\d{2})\.?(\d)?(\d)?\.?([A-Z])?$")


def normalize_code(code: str | None) -> str | None:
    """'56.10.A' / '5610A' / '56.10 A' → '5610A'. Returns None for empty input."""
    if code is None or (isinstance(code, float) and code != code):  # None / NaN
        return None
    cleaned = re.sub(r"[\s.]", "", str(code).upper())
    return cleaned if cleaned and cleaned != "NAN" else None


def division(code: str | None) -> str | None:
    """2-digit division ('56') of a normalised code."""
    code = normalize_code(code)
    return code[:2] if code and code[:2].isdigit() else None


def section_pkd2007(code: str | None) -> str | None:
    div = division(code)
    if div is None:
        return None
    d = int(div)
    for letter, lo, hi in _PKD2007_SECTIONS:
        if lo <= d <= hi:
            return letter
    return None


# --------------------------------------------------------------------------- PKD 2025
_PKD2025_SECTIONS: list[tuple[str, int, int]] = [
    ("A", 1, 3), ("B", 5, 9), ("C", 10, 33), ("D", 35, 35), ("E", 36, 39), ("F", 41, 43),
    ("G", 46, 47), ("H", 49, 53), ("I", 55, 56), ("J", 58, 60), ("K", 61, 63), ("L", 64, 66),
    ("M", 68, 68), ("N", 69, 75), ("O", 77, 82), ("P", 84, 84), ("Q", 85, 85), ("R", 86, 88),
    ("S", 90, 93), ("T", 94, 96), ("U", 97, 98), ("V", 99, 99),
]

PKD2025_SECTION_NAMES_EN = {
    "A": "Agriculture, forestry & fishing",
    "B": "Mining",
    "C": "Manufacturing",
    "D": "Energy supply",
    "E": "Water & waste",
    "F": "Construction",
    "G": "Wholesale & retail trade",
    "H": "Transport & storage",
    "I": "Accommodation & food",
    "J": "Publishing, broadcasting & media",
    "K": "Telecoms, IT & information services",
    "L": "Finance & insurance",
    "M": "Real estate",
    "N": "Professional & technical",
    "O": "Administrative & support",
    "P": "Public administration",
    "Q": "Education",
    "R": "Health & social work",
    "S": "Arts, sports & recreation",
    "T": "Other services (incl. repair)",
    "U": "Households as employers",
    "V": "Extraterritorial orgs",
}

# Division labels that differ from PKD 2007; others reuse PKD2007_DIVISION_NAMES_EN.
_PKD2025_DIVISION_OVERRIDES_EN = {
    "46": "Wholesale trade (incl. vehicles)",
    "47": "Retail trade (incl. vehicles)",
    "59": "Film, video & music",
    "60": "Broadcasting & news agencies",
    "62": "IT services & programming",
    "63": "Computing infra & info services",
    "95": "Repair (computers, household goods, vehicles)",
}
PKD2025_DIVISION_NAMES_EN = {
    **{k: v for k, v in PKD2007_DIVISION_NAMES_EN.items() if k != "45"},
    **_PKD2025_DIVISION_OVERRIDES_EN,
}


def section_pkd2025(code: str | None) -> str | None:
    div = division(code)
    if div is None:
        return None
    d = int(div)
    for letter, lo, hi in _PKD2025_SECTIONS:
        if lo <= d <= hi:
            return letter
    return None


@lru_cache(maxsize=1)
def _key_2007_to_2025() -> dict[str, str]:
    from src.transform.pkd_key import primary_map

    return primary_map()


def to_pkd2025(code: str | None, pkd_year: str | None) -> str | None:
    """Unify a subclass code to PKD 2025 (PKD 2007 via the official GUS interpretive 1:1 key)."""
    code = normalize_code(code)
    if code is None:
        return None
    if str(pkd_year) == "2025":
        return code
    if str(pkd_year) == "2007":
        return _key_2007_to_2025().get(code)
    return None
