import unittest

from app.core.excluded_stores import (
    EXCLUDED_STORE_IDS,
    EXCLUDED_STORE_NAMES,
    EXCLUDED_SHEET_LOCATIONS,
    is_excluded_sheet_location,
    is_excluded_store_id,
    is_excluded_store_name,
    normalize_store_name,
)


class TestExcludedStores(unittest.TestCase):
    def test_exact_excluded_store_ids(self):
        self.assertEqual(EXCLUDED_STORE_IDS, frozenset({1, 9, 10, 13, 14, 24, 28}))
        self.assertNotIn(31, EXCLUDED_STORE_IDS)
        self.assertTrue(is_excluded_store_id(28))
        self.assertFalse(is_excluded_store_id(31))

    def test_names_and_sheet_locations_are_normalized(self):
        self.assertEqual(len(EXCLUDED_STORE_NAMES), 7)
        self.assertEqual(len(EXCLUDED_SHEET_LOCATIONS), 14)
        self.assertTrue(is_excluded_store_name("  ТРЦ   King Cross  "))
        self.assertTrue(is_excluded_store_name("ТРЦ-King-Cross"))
        self.assertTrue(is_excluded_sheet_location("Ябко Львів (Victoria Gardens 2)"))
        self.assertFalse(is_excluded_store_name("ТЦ Форум"))

    def test_nfkc_casefold_and_punctuation_normalization(self):
        self.assertEqual(
            normalize_store_name("  ТЦ  Victoria-Gardens  "),
            normalize_store_name("ТЦ Victoria Gardens"),
        )
