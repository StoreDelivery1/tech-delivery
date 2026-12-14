import unicodedata


EXCLUDED_STORE_IDS = frozenset({1, 9, 10, 13, 14, 24, 28})

EXCLUDED_STORE_NAMES = frozenset(
    {
        "ТРЦ Victoria Gardens (Паркінг)",
        "ТРЦ Victoria Gardens",
        "Victoria Gardens",
        "Victoria Gardens 2",
        "ТРЦ King Cross",
        "King Cross",
        "ТЦ Great",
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
        "Great",
        "ТЦ Great",
        "Ябко Львів (ТЦ Great)",
    }
)


def normalize_location_name(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold().strip()
    value = value.translate(
        str.maketrans(
            {
                "\u2018": "",
                "\u2019": "",
                "\u201b": "",
                "\u02bb": "",
                "\u02bc": "",
                "\u0060": "",
                "\u00b4": "",
            }
        )
    )
    value = "".join(
        " " if unicodedata.category(char).startswith(("P", "Z")) else char
        for char in value
    )
    return " ".join(value.split())


_EXCLUDED_NORMALIZED_LOCATIONS = {
    normalize_location_name(location)
    for location in EXCLUDED_STORE_NAMES | EXCLUDED_SHEET_LOCATIONS
}
_EXCLUDED_COMPACT_LOCATIONS = {
    location.replace(" ", "") for location in _EXCLUDED_NORMALIZED_LOCATIONS
}


def is_excluded_location(value: str) -> bool:
    normalized = normalize_location_name(value)
    return (
        normalized in _EXCLUDED_NORMALIZED_LOCATIONS
        or normalized.replace(" ", "") in _EXCLUDED_COMPACT_LOCATIONS
    )


SHEET_LOCATION_STORE_NAMES = {
    "Гавришкевича": "Гавришкевича 5",
    "Гавришкевича 5": "Гавришкевича 5",
    "Галицька": "Галицька 1",
    "Галицька 1": "Галицька 1",
    "Appleroom Львів (Городоцька 3)": "Городоцька 3",
    "Городоцька": "Городоцька 3",
    "Городоцька 3": "Городоцька 3",
    "Ябко Львів (ГОРОДОЦЬКА)": "ГОРОДОЦЬКА",
    "Пр. Свободи 35": "Пр. Свободи 35",
    "Appleroom Львів (Пр. Свободи 35)": "Пр. Свободи 35",
    "Свободи 35": "Пр. Свободи 35",
    "Пр. Шевченка": "Пр. Шевченка 3",
    "Пр. Шевченка 3": "Пр. Шевченка 3",
    "Appleroom Львів (Пр. Шевченка 3)": "Пр. Шевченка 3",
    "Ябко Львів (Пр.Шевченка)": "Пр. Шевченка",
    "Ябко Львів (Пр. Шевченка)": "Пр. Шевченка",
    "Appleroom Львів (ТРЦ Спартак)": "ТРЦ Спартак",
    "Пр. Свободи 9": "Пр. Свободи 9",
    "Свободи 9": "Пр. Свободи 9",
    "Appleroom Львів (Пр.Свободи 9)": "Пр. Свободи 9",
    "Сервісний Центр": "Сервісний Центр",
    "Відділ сервісу": "Сервісний Центр",
    "Відділ сервісу ( клієнтські ремонти)": "Сервісний Центр",
    "Appleroom Львів (ТЦ Форум)": "ТЦ Форум",
    "Ябко Львів (Привокзальна)": "Привокзальна",
    "Ябко Львів (Проспект)": "Проспект",
    "Ябко Львів (Спартак)": "Спартак",
    "Ябко Львів (ТРЦ NewPoint)": "ТРЦ NewPoint",
    "Ябко Львів (Форум)": "Форум",
    "Ябко Львів (ШЕВСЬКА)": "ШЕВСЬКА",
    "Львівський ГО": "ЛГО",
}

UNRESOLVED_SHEET_LOCATIONS = {}

NON_STORE_COURIER_DEPARTMENTS = {
    "Відділ транспортної логістики",
}

SHEET_LOCATION_DISPLAY_NAMES = {
    "Відділ сервісу ( клієнтські ремонти)": "Сервіс Данилишина",
    "Львівський ГО": "ЛГО",
}

STORE_NAME_DISPLAY_NAMES = {
    SHEET_LOCATION_STORE_NAMES[location]: display_name
    for location, display_name in SHEET_LOCATION_DISPLAY_NAMES.items()
    if location in SHEET_LOCATION_STORE_NAMES
}