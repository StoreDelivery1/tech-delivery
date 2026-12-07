import hashlib
import hmac
import json
import time
import unittest
from urllib.parse import urlencode

from app.core.telegram_auth import TelegramAuthError, validate_init_data

BOT_TOKEN = "123456:TEST_TOKEN"


def make_init_data(user_id=42, auth_date=None, token=BOT_TOKEN, tamper=False):
    fields = {
        "auth_date": str(auth_date if auth_date is not None else int(time.time())),
        "query_id": "AAH",
        "user": json.dumps({"id": user_id, "first_name": "Test"}, separators=(",", ":")),
    }
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if tamper:
        fields["user"] = json.dumps({"id": 1, "first_name": "Evil"}, separators=(",", ":"))
    return urlencode(fields)


class TestTelegramInitData(unittest.TestCase):
    def test_valid_data_returns_user(self):
        user = validate_init_data(make_init_data(user_id=777), BOT_TOKEN, 86400)
        self.assertEqual(user["id"], 777)

    def test_tampered_user_is_rejected(self):
        with self.assertRaises(TelegramAuthError):
            validate_init_data(make_init_data(tamper=True), BOT_TOKEN, 86400)

    def test_other_bot_signature_is_rejected(self):
        with self.assertRaises(TelegramAuthError):
            validate_init_data(make_init_data(token="999:OTHER"), BOT_TOKEN, 86400)

    def test_expired_data_is_rejected(self):
        old = int(time.time()) - 2 * 86400
        with self.assertRaises(TelegramAuthError):
            validate_init_data(make_init_data(auth_date=old), BOT_TOKEN, 86400)

    def test_missing_hash_and_empty_data_are_rejected(self):
        with self.assertRaises(TelegramAuthError):
            validate_init_data("auth_date=1&user=%7B%7D", BOT_TOKEN, 86400)
        with self.assertRaises(TelegramAuthError):
            validate_init_data("", BOT_TOKEN, 86400)

    def test_missing_bot_token_is_rejected(self):
        with self.assertRaises(TelegramAuthError):
            validate_init_data(make_init_data(), "", 86400)


if __name__ == "__main__":
    unittest.main()
