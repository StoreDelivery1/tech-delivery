import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.base import Base
from app.models.order import Order  # noqa: F401
from app.models.store import Store, StoreNetwork
from app.models.user import User, UserRole, UserStatus
from app.services.store_search_service import StoreSearchService, switch_layout, transliterate

A, J = StoreNetwork.APPLE_ROOM, StoreNetwork.JABKO
# Real store list from production (excluded IDs 1, 9, 10, 13, 14, 24, 28 included on purpose).
STORES = [
    (1, "ТРЦ Victoria Gardens (Паркінг)", "Гавришкевича 5", A), (2, "Гавришкевича 5", "Гавришкевича 5", A),
    (3, "Галицька 1", "Галицька 1", A), (4, "Городоцька 3", "Городоцька 3", A),
    (5, "Пр. Свободи 35", "Пр. Свободи 35", A), (6, "Пр. Шевченка 3", "Пр. Шевченка 3", A),
    (7, "Пр. Свободи 9", "Пр. Свободи 9", A), (8, "Сервісний Центр", "Сервісний Центр", A),
    (9, "ТРЦ King Cross", "Стрийська 30", A), (10, "ТРЦ Victoria Gardens", "Кульпарківська 226А", A),
    (11, "ТРЦ Спартак", "ТРЦ Спартак", A), (12, "ТЦ Форум", "Під Дубом 7Б", A),
    (13, "Victoria Gardens", "Кульпарківська 226А", J), (14, "Victoria Gardens 2", "Кульпарківська 226А", J),
    (15, "ГОРОДОЦЬКА", "ГОРОДОЦЬКА", J), (16, "Дорошенка", "Дорошенка", J), (17, "Пр. Шевченка", "Пр. Шевченка", J),
    (18, "Привокзальна", "Привокзальна", J), (19, "Проспект", "Проспект", J), (20, "Сервісний Центр", "Сервісний Центр", J),
    (21, "Спартак", "Спартак", J), (22, "Театральна", "Театральна", J), (23, "ТРЦ NewPoint", "ТРЦ NewPoint", J),
    (24, "ТЦ Great", "ТЦ Great", J), (25, "Форум", "Форум", J), (26, "Франка", "Франка", J),
    (27, "ШЕВСЬКА", "ШЕВСЬКА", J), (28, "King Cross", "Стрийська 30", J), (29, "ЛГО", "Дорошенка 29", A),
    (34, "Сервіс Данилишина", "Данилишина", J),
]


class TestStoreSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(cls.engine)
        cls.db = Session(cls.engine)
        cls.db.add_all([
            Store(id=i, name=n, address=a, city="Львів", latitude=0, longitude=0, network=net, is_active=True)
            for i, n, a, net in STORES
        ])
        cls.db.commit()

    def ids(self, query, exclude=None):
        matches, suggestions = StoreSearchService.split_matches(
            StoreSearchService.search(self.db, query, exclude)
        )
        return [s.id for s in matches], [s.id for s in suggestions]

    def test_helpers(self):
        self.assertEqual(transliterate("forum"), "форум")
        self.assertEqual(transliterate("shevska"), "шевска")
        self.assertEqual(switch_layout("ajhev"), "форум")

    def test_both_networks_without_choosing(self):
        self.assertEqual(set(self.ids("фор")[0]), {12, 25})
        self.assertEqual(set(self.ids("спартак")[0]), {11, 21})

    def test_latin_layout_and_typos(self):
        self.assertIn(25, self.ids("forum")[0])
        self.assertIn(25, self.ids("ajhev")[0])
        self.assertIn(25, self.ids("форм")[0])
        self.assertIn(21, self.ids("спартк")[0])
        self.assertIn(27, self.ids("shevska")[0])
        self.assertIn(26, self.ids("franka")[0])

    def test_stop_words_aliases_and_network_words(self):
        self.assertIn(12, self.ids("тц форум")[0])
        self.assertEqual(set(self.ids("сц")[0]), {8, 20})
        self.assertIn(18, self.ids("вокзал")[0])
        self.assertEqual(self.ids("ябко форум")[0], [25])
        self.assertEqual(self.ids("епл спартак")[0], [11])

    def test_excluded_and_own_store_never_shown(self):
        self.assertEqual(self.ids("victoria")[0], [])
        self.assertEqual(self.ids("king")[0], [])
        self.assertNotIn(25, self.ids("форум", exclude={25})[0])

    def test_auto_select_only_when_unambiguous(self):
        results = StoreSearchService.search(self.db, "театральна")
        self.assertEqual(StoreSearchService.auto_select(results).id, 22)
        self.assertIsNone(StoreSearchService.auto_select(StoreSearchService.search(self.db, "фор")))

    def test_suggestions_when_nothing_matches(self):
        matches, suggestions = self.ids("тетральнаа")
        self.assertTrue(22 in matches or 22 in suggestions)
        self.assertEqual(self.ids("zzzzqqq"), ([], []))

    def test_frequent_destinations(self):
        seller = User(full_name="S", role=UserRole.SELLER, status=UserStatus.ACTIVE, store_id=25)
        self.db.add(seller)
        self.db.commit()
        for n, to in enumerate([22, 22, 22, 26, 26, 9, 18], start=1):
            self.db.add(Order(number=f"2026-{n:06d}", from_store_id=25, to_store_id=to, created_by=seller.id, description="x"))
        self.db.commit()
        frequent = StoreSearchService.frequent_destinations(self.db, seller.id, own_store_id=25)
        self.assertEqual([s.id for s in frequent], [22, 26, 18])  # 9 is excluded
        self.assertEqual([s.id for s in StoreSearchService.frequent_sources(self.db, 22)], [25])

    def test_button_label_adds_address_for_duplicates(self):
        stores = [self.db.get(Store, 8), self.db.get(Store, 20), self.db.get(Store, 29)]
        self.assertEqual(StoreSearchService.button_label(stores[2], stores), "🏬 ЛГО")
        self.assertIn("Appleroom", StoreSearchService.button_label(stores[0], stores))


if __name__ == "__main__":
    unittest.main()
