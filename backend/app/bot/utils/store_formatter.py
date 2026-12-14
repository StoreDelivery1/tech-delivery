from app.models.store import Store, StoreNetwork
from app.core.store_location_mapping import STORE_NAME_DISPLAY_NAMES

_NETWORK_LABELS = {
    StoreNetwork.APPLE_ROOM: "🍏 Appleroom",
    StoreNetwork.JABKO: "🍎 Ябко",
}

def display_store_name(store: Store | None) -> str:
    if store is None:
        return "—"

    return STORE_NAME_DISPLAY_NAMES.get(store.name, store.name)


# Warehouses are shown without a network: they serve every store, whatever
# network they are filed under in the database.
WAREHOUSE_STORE_NAMES = frozenset({"ЛГО"})


def is_warehouse(store: Store | None) -> bool:
    return store is not None and store.name in WAREHOUSE_STORE_NAMES


def format_store_name(store: Store | None) -> str:
    """Format a store's display name with its network prefix, e.g. '🍎 Ябко — Форум'."""
    if store is None:
        return "—"

    if is_warehouse(store):
        return f"🏬 {display_store_name(store)}"

    network_name = _NETWORK_LABELS.get(store.network, "🏪 Невідома мережа")
    return f"{network_name} — {display_store_name(store)}"
