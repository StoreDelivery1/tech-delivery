import unittest

from app.bot.keyboards.order_inline import (
    confirm_decline_order_keyboard,
    delivering_keyboard,
    picked_up_keyboard,
)
from app.bot.handlers.courier import is_free_orders_button


class TestCourierButton(unittest.TestCase):
    def test_accepts_current_and_legacy_button_labels(self):
        self.assertTrue(is_free_orders_button("📦 Вільні заявки"))
        self.assertTrue(is_free_orders_button("📦 Вільні замовлення"))

    def test_decline_button_is_available_for_accepted_and_picked_up_orders(self):
        for keyboard in (picked_up_keyboard(42), delivering_keyboard(42)):
            buttons = [
                button
                for row in keyboard.inline_keyboard
                for button in row
            ]
            self.assertTrue(
                any(
                    button.text == "❌ Відмовитися від замовлення"
                    and button.callback_data == "decline:42"
                    for button in buttons
                )
            )

    def test_decline_confirmation_offers_confirm_and_cancel(self):
        buttons = [
            button
            for row in confirm_decline_order_keyboard(42).inline_keyboard
            for button in row
        ]
        self.assertEqual(
            [button.callback_data for button in buttons],
            ["decline_confirm:42", "decline_cancel:42"],
        )

    def test_picked_up_keyboard_keeps_pickup_action_label(self):
        buttons = [
            button
            for row in picked_up_keyboard(42).inline_keyboard
            for button in row
        ]
        self.assertTrue(
            any(
                button.text == "📦 Забрав товар"
                and button.callback_data == "pickup:42"
                for button in buttons
            )
        )


if __name__ == "__main__":
    unittest.main()
