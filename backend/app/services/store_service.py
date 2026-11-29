from sqlalchemy import or_
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.store_location_mapping import (
    EXCLUDED_STORE_IDS,
    is_excluded_location,
)
from app.database.base import Base
from app.models.order import Order
from app.models.store import Store, StoreNetwork
from app.models.user import User
from app.schemas.store import StoreCreate


class StoreService:

    @staticmethod
    def is_available_for_work(store: Store) -> bool:
        return (
            store.is_active
            and store.id not in EXCLUDED_STORE_IDS
            and not is_excluded_location(store.name)
        )

    @staticmethod
    def get_stores(
        db: Session,
    ) -> list[Store]:

        stores = (
            db.query(Store)
            .order_by(Store.id)
            .all()
        )
        return [store for store in stores if StoreService.is_available_for_work(store)]

    @staticmethod
    def get_store(
        db: Session,
        store_id: int,
    ) -> Store:

        store = db.get(Store, store_id)

        if store is None:
            raise ValueError("Store not found")

        return store

    @staticmethod
    def get_active_store(
        db: Session,
        store_id: int,
    ) -> Store:
        store = StoreService.get_store(db, store_id)
        if not StoreService.is_available_for_work(store):
            raise ValueError("Store is not available for new operations")
        return store

    @staticmethod
    def get_stores_by_network(
        db: Session,
        network: StoreNetwork | str,
    ) -> list[Store]:

        if isinstance(network, str):
            network = StoreNetwork(network)

        stores = (
            db.query(Store)
            .filter(Store.network == network)
            .order_by(Store.id)
            .all()
        )
        return [store for store in stores if StoreService.is_available_for_work(store)]

    @staticmethod
    def search_stores(
        db: Session,
        query: str,
        network: StoreNetwork | str,
    ) -> list[Store]:

        if isinstance(network, str):
            network = StoreNetwork(network)

        normalized_query = (query or "").strip().lower()

        if not normalized_query:
            return StoreService.get_stores_by_network(db, network)

        like_query = f"%{normalized_query}%"

        stores = (
            db.query(Store)
            .filter(Store.network == network)
            .filter(
                or_(
                    Store.name.ilike(like_query),
                    Store.address.ilike(like_query),
                    Store.city.ilike(like_query),
                )
            )
            .order_by(Store.id)
            .all()
        )
        return [store for store in stores if StoreService.is_available_for_work(store)]

    @staticmethod
    def create_store(
        db: Session,
        store: StoreCreate,
    ) -> Store:
        if is_excluded_location(store.name):
            raise ValueError("This store location is excluded from the system")

        new_store = Store(
            **store.model_dump(),
        )

        db.add(new_store)
        db.commit()
        db.refresh(new_store)

        return new_store

    @staticmethod
    def update_store(
        db: Session,
        store_id: int,
        data: StoreCreate,
    ) -> Store:

        store = StoreService.get_store(
            db,
            store_id,
        )
        if store_id in EXCLUDED_STORE_IDS or is_excluded_location(store.name):
            raise ValueError("This store location is excluded from the system")
        if is_excluded_location(data.name):
            raise ValueError("This store location is excluded from the system")

        for key, value in data.model_dump().items():
            setattr(store, key, value)

        db.commit()
        db.refresh(store)

        return store

    @staticmethod
    def delete_store(
        db: Session,
        store_id: int,
    ) -> None:

        store = StoreService.get_store(
            db,
            store_id,
        )

        if store_id in EXCLUDED_STORE_IDS or is_excluded_location(store.name):
            raise ValueError("This store location cannot be physically deleted")

        reference_tables = {
            table.name: table
            for table in (
                *Base.metadata.tables.values(),
                Order.__table__,
                User.__table__,
            )
        }
        for table in reference_tables.values():
            if table.name == Store.__tablename__:
                continue
            for column in table.columns:
                if any(
                    foreign_key.target_fullname == f"{Store.__tablename__}.id"
                    for foreign_key in column.foreign_keys
                ):
                    has_reference = db.execute(
                        select(column).where(column == store_id).limit(1)
                    ).first()
                    if has_reference is not None:
                        raise ValueError(
                            "Store cannot be deleted while dependent records exist"
                        )

        db.delete(store)
        db.commit()