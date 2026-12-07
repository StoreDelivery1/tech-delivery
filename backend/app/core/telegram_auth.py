"""Validation of Telegram Mini App ``initData``.

See https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
"""

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


class TelegramAuthError(ValueError):
    pass


def validate_init_data(init_data: str, bot_token: str, max_age_seconds: int) -> dict:
    """Return the Telegram user dict if ``init_data`` is signed by ``bot_token``."""
    if not bot_token:
        raise TelegramAuthError("Bot token is not configured")
    if not init_data:
        raise TelegramAuthError("Missing init data")

    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise TelegramAuthError("Malformed init data") from exc

    data = dict(pairs)
    if len(data) != len(pairs):
        raise TelegramAuthError("Duplicate init data fields")

    received_hash = data.pop("hash", None)
    if not received_hash:
        raise TelegramAuthError("Missing hash")

    check_string = "\n".join(f"{key}={data[key]}" for key in sorted(data))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected_hash = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected_hash, received_hash):
        raise TelegramAuthError("Invalid signature")

    try:
        auth_date = int(data.get("auth_date", "0"))
    except ValueError as exc:
        raise TelegramAuthError("Invalid auth_date") from exc
    now = int(time.time())
    if auth_date <= 0 or now - auth_date > max_age_seconds or auth_date - now > 60:
        raise TelegramAuthError("Init data expired")

    try:
        user = json.loads(data.get("user", ""))
        int(user["id"])
    except (ValueError, KeyError, TypeError) as exc:
        raise TelegramAuthError("Missing user") from exc
    return user
