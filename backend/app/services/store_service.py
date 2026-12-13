from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models.store import Store, StoreNetwork
from app.schemas.store import StoreCreate
from app.core.excluded_stores import (
    EXCLUDED_STORE_IDS,
    is_excluded_store_name,
)


class StoreService:

    @staticmethod
    def get_stores(
        db: Session,
    ) -> list[Store]:

        stores = (
            db.query(Store)
            .filter(~Store.id.in_(tuple(sorted(EXCLUDED_STORE_IDS))))
            .order_by(Store.id)
            .all()
        )
        return [
            store
            for store in stores
            if not is_excluded_store_name(store.name)
        ]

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
    def get_stores_by_network(
        db: Session,
        network: StoreNetwork | str,
    ) -> list[Store]:

        if isinstance(network, str):
            network = StoreNetwork(network)

        stores = (
            db.query(Store)
            .filter(Store.network == network)
            .filter(~Store.id.in_(tuple(sorted(EXCLUDED_STORE_IDS))))
            .order_by(Store.id)
            .all()
        )
        return [
            store
            for store in stores
            if not is_excluded_store_name(store.name)
        ]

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
            .filter(~Store.id.in_(tuple(sorted(EXCLUDED_STORE_IDS))))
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
        return [
            store
            for store in stores
            if not is_excluded_store_name(store.name)
        ]

    @staticmethod
    def create_store(
        db: Session,
        store: StoreCreate,
    ) -> Store:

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

        db.delete(store)
        db.commit()