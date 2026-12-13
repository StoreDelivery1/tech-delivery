import unicodedata
import re


EXCLUDED_STORE_IDS = frozenset({1, 9, 10, 13, 14, 24, 28})

EXCLUDED_STORE_NAMES = frozenset(
    {
        "ТРЦ Victoria Gardens (Паркінг)",
        "ТРЦ King Cross",
        "ТРЦ Victoria Gardens",
        "Victoria Gardens",
        "Victoria Gardens 2",
        "ТЦ Great",
        "King Cross",
    }
)

EXCLUDED_SHEET_LOCATIONS = frozenset(
    {
        "King Cross",
        "ТРЦ King Cross",
        "Appleroom Львів (ТРЦ King Cross)",
        "Ябко Львів King Cross",
        "Victoria Gardens",
        "Victoria Gardens 2",
        "ТРЦ Victoria Gardens",
        "ТРЦ Victoria Gardens (Паркінг)",
        "Appleroom Львів (ТРЦ Victoria Gardens [Паркінг])",
        "Appleroom Львів (ТРЦ Victoria Gardens)",
        "Ябко Львів (Victoria Gardens 2)",
        "Ябко Львів (Victoria Gardens)",
        "Ябко Львів (ТЦ Great)",
        "ТЦ Great",
    }
)


def normalize_store_name(value: str | None) -> str:
    if not value:
        return ""
    normalized = unicodedata.normalize("NFKC", str(value)).strip().casefold()
    normalized = re.sub(r"[^\w]+", " ", normalized, flags=re.UNICODE)
    return " ".join(normalized.split())


_NORMALIZED_EXCLUDED_NAMES = {
    normalize_store_name(name)
    for name in EXCLUDED_STORE_NAMES
}
_NORMALIZED_EXCLUDED_LOCATIONS = {
    normalize_store_name(location)
    for location in EXCLUDED_SHEET_LOCATIONS
}


def is_excluded_store_id(store_id: int | None) -> bool:
    return store_id in EXCLUDED_STORE_IDS


def is_excluded_store_name(store_name: str | None) -> bool:
    return normalize_store_name(store_name) in _NORMALIZED_EXCLUDED_NAMES


def is_excluded_sheet_location(location: str | None) -> bool:
    return normalize_store_name(location) in _NORMALIZED_EXCLUDED_LOCATIONS
