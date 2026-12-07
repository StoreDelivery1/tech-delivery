import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database.base import Base
from app.models.store import Store, StoreNetwork
from app.seeds.seed import _add_missing_stores


class TestSeedStoreSafety(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    @staticmethod
    def _store(name: str, store_id: int | None = None) -> Store:
        return Store(
            id=store_id,
            name=name,
            address="Address",
            city="Lviv",
            latitude=49.0,
            longitude=24.0,
            network=StoreNetwork.JABKO,
            is_active=True,
        )

    def test_seed_store_population_is_additive_and_never_recreates_excluded_locations(self):
        existing_store = self._store("Existing Store", store_id=100)
        archived_store = self._store("Victoria Gardens", store_id=1)
        self.db.add_all([existing_store, archived_store])
        self.db.commit()

        _add_missing_stores(
            self.db,
            [
                self._store("Existing Store"),
                self._store("King-Cross"),
                self._store("Ябко Львів (ТЦ Great)"),
                self._store("New Active Store"),
            ],
        )
        self.db.commit()

        stores = self.db.query(Store).order_by(Store.id).all()
        self.assertEqual(len(stores), 3)
        self.assertIsNotNone(self.db.get(Store, 1))
        self.assertEqual(
            {store.name for store in stores},
            {"Existing Store", "Victoria Gardens", "New Active Store"},
        )


if __name__ == "__main__":
    unittest.main()
