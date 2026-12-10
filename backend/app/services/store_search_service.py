"""Forgiving store search for sellers.

Understands Latin transliteration (forum → форум), text typed in the wrong
keyboard layout (ajhev → форум), small typos (форм → форум), ignores words like
«ТЦ»/«ТРЦ», knows store nicknames and the network names (ябко / appleroom).
"""

import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.bot.utils.store_formatter import display_store_name
from app.models.order import Order
from app.models.store import Store, StoreNetwork
from app.services.store_service import StoreService

# Nicknames sellers use for stores: store name in the DB → extra search words.
STORE_ALIASES: dict[str, list[str]] = {
    "Сервісний Центр": ["сц", "сервіс", "сервісний"],
    "Сервіс Данилишина": ["данилишина", "сервіс"],
    "ЛГО": ["львівський го", "головний офіс", "офіс", "го", "склад"],
    "ШЕВСЬКА": ["шевська", "склад"],
    "Привокзальна": ["вокзал"],
    "Пр. Свободи 35": ["свободи"],
    "Пр. Свободи 9": ["свободи"],
    "Проспект": ["свободи"],
    "ТРЦ NewPoint": ["нью поінт", "ньюпоінт"],
    "ТЦ Форум": ["форум"],
    "Форум": ["форум"],
    "ТРЦ Спартак": ["спартак"],
}

NETWORK_KEYWORDS: dict[StoreNetwork, set[str]] = {
    StoreNetwork.JABKO: {"ябко", "jabko", "yabko", "ябка"},
    StoreNetwork.APPLE_ROOM: {"appleroom", "apple", "епл", "еплрум", "епплрум", "ар", "ap"},
}

STOP_WORDS = {"тц", "трц", "пр", "просп", "проспект", "вул", "вулиця", "магазин", "м"}

_LATIN_MULTI = [
    ("shch", "щ"), ("sch", "щ"), ("zh", "ж"), ("kh", "х"), ("ts", "ц"), ("ch", "ч"),
    ("sh", "ш"), ("yu", "ю"), ("ju", "ю"), ("ya", "я"), ("ja", "я"), ("ye", "є"),
    ("yi", "ї"), ("ii", "ій"),
]
_LATIN_SINGLE = {
    "a": "а", "b": "б", "c": "к", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "г",
    "i": "і", "j": "й", "k": "к", "l": "л", "m": "м", "n": "н", "o": "о", "p": "п",
    "q": "к", "r": "р", "s": "с", "t": "т", "u": "у", "v": "в", "w": "в", "x": "кс",
    "y": "и", "z": "з",
}
_EN_TO_UK_LAYOUT = dict(zip(
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.`",
    "йцукенгшщзхїфівапролджєячсмитьбю'",
))


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    text = text.replace("’", "'").replace("ʼ", "'").replace("ё", "е")
    text = re.sub(r"[^\w']+", " ", text)
    return " ".join(text.split())


def transliterate(text: str) -> str:
    out = text
    for latin, cyr in _LATIN_MULTI:
        out = out.replace(latin, cyr)
    return "".join(_LATIN_SINGLE.get(ch, ch) for ch in out)


def switch_layout(text: str) -> str:
    return "".join(_EN_TO_UK_LAYOUT.get(ch, ch) for ch in text.casefold())


def _tokens(text: str) -> list[str]:
    # Soft sign and apostrophe are dropped on both sides: Latin input cannot express them.
    words = normalize(text).replace("ь", "").replace("'", "").split()
    return [t for t in words if t and t not in STOP_WORDS]


@dataclass
class SearchResult:
    store: Store
    score: float


class StoreSearchService:
    MAX_RESULTS = 8
    AUTO_SELECT_SCORE = 90
    MIN_SCORE = 55

    @staticmethod
    def _store_words(store: Store) -> list[str]:
        texts = [store.name, display_store_name(store), store.address or ""]
        texts += STORE_ALIASES.get(store.name, [])
        words: list[str] = []
        for text in texts:
            phrase = " ".join(_tokens(text))
            if phrase:
                words.append(phrase)
                words.extend(phrase.split())
        return list(dict.fromkeys(words))

    @staticmethod
    def _token_score(token: str, words: list[str]) -> float:
        best = 0.0
        for word in words:
            if word == token:
                return 100.0
            if word.startswith(token):
                best = max(best, 95.0 if len(token) >= 2 else 70.0)
            elif len(token) >= 3 and token in word:
                best = max(best, 80.0)
            elif len(token) >= 3:
                ratio = SequenceMatcher(None, token, word[: max(len(token) + 1, 3)]).ratio()
                whole = SequenceMatcher(None, token, word).ratio()
                best = max(best, 75.0 * max(ratio, whole))
        return best

    @staticmethod
    def _query_variants(query: str) -> list[list[str]]:
        raw = query or ""
        variants = []
        for candidate in (raw, transliterate(normalize(raw)), switch_layout(raw)):
            tokens = _tokens(candidate)
            if tokens and tokens not in variants:
                variants.append(tokens)
        return variants

    @staticmethod
    def _extract_network(tokens: list[str]) -> tuple[StoreNetwork | None, list[str]]:
        for network, keywords in NETWORK_KEYWORDS.items():
            if any(t in keywords for t in tokens):
                rest = [t for t in tokens if t not in keywords]
                return network, rest
        return None, tokens

    @staticmethod
    def search(
        db: Session,
        query: str,
        exclude_store_ids: set[int] | None = None,
        stores: list[Store] | None = None,
    ) -> list[SearchResult]:
        exclude = exclude_store_ids or set()
        candidates = [
            s for s in (stores if stores is not None else StoreService.get_stores(db))
            if s.id not in exclude
        ]
        best: dict[int, float] = {}
        for tokens in StoreSearchService._query_variants(query):
            network, tokens = StoreSearchService._extract_network(tokens)
            pool = [s for s in candidates if network is None or s.network == network]
            if not tokens:
                for store in pool:
                    best[store.id] = max(best.get(store.id, 0), 60.0)
                continue
            for store in pool:
                words = StoreSearchService._store_words(store)
                score = min(StoreSearchService._token_score(t, words) for t in tokens)
                if score > best.get(store.id, 0):
                    best[store.id] = score
        by_id = {s.id: s for s in candidates}
        results = [SearchResult(by_id[sid], sc) for sid, sc in best.items() if sc > 0]
        results.sort(key=lambda r: (-r.score, display_store_name(r.store).casefold()))
        return results

    @staticmethod
    def split_matches(results: list[SearchResult]) -> tuple[list[Store], list[Store]]:
        """(confident matches, «did you mean» suggestions)."""
        good = [r.store for r in results if r.score >= StoreSearchService.MIN_SCORE]
        if good:
            return good[: StoreSearchService.MAX_RESULTS], []
        return [], [r.store for r in results if r.score >= 35][:3]

    @staticmethod
    def auto_select(results: list[SearchResult]) -> Store | None:
        """A single clearly best match that can be chosen without asking."""
        strong = [r for r in results if r.score >= StoreSearchService.AUTO_SELECT_SCORE]
        if len(strong) == 1:
            others = [r for r in results if r is not strong[0] and r.score >= StoreSearchService.MIN_SCORE]
            if not others or others[0].score < strong[0].score - 15:
                return strong[0].store
        return None

    @staticmethod
    def frequent_destinations(db: Session, user_id: int, own_store_id: int | None, limit: int = 6) -> list[Store]:
        rows = (
            db.query(Order.to_store_id, func.count(Order.id).label("n"))
            .filter(Order.created_by == user_id)
            .group_by(Order.to_store_id)
            .order_by(func.count(Order.id).desc())
            .limit(limit * 2)
            .all()
        )
        return StoreSearchService._available_in_order(db, [r[0] for r in rows], own_store_id, limit)

    @staticmethod
    def frequent_sources(db: Session, store_id: int, limit: int = 6) -> list[Store]:
        rows = (
            db.query(Order.from_store_id, func.count(Order.id).label("n"))
            .filter(Order.to_store_id == store_id)
            .group_by(Order.from_store_id)
            .order_by(func.count(Order.id).desc())
            .limit(limit * 2)
            .all()
        )
        return StoreSearchService._available_in_order(db, [r[0] for r in rows], store_id, limit)

    @staticmethod
    def _available_in_order(db: Session, ids: list[int], exclude_id: int | None, limit: int) -> list[Store]:
        available = {s.id: s for s in StoreService.get_stores(db)}
        result = [available[i] for i in ids if i in available and i != exclude_id]
        return result[:limit]

    @staticmethod
    def button_label(store: Store, stores_in_view: list[Store] | None = None) -> str:
        """«🍎 Ябко — Форум», plus the address when the name alone is ambiguous."""
        from app.bot.utils.store_formatter import format_store_name

        label = format_store_name(store)
        same = [
            s for s in (stores_in_view or [])
            if s.id != store.id and normalize(display_store_name(s)) == normalize(display_store_name(store))
        ]
        address = (store.address or "").strip()
        if same and address and normalize(address) != normalize(store.name):
            label = f"{label} ({address})"
        return label
