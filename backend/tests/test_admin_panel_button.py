import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from app.bot.handlers import admin as admin_handlers
from app.bot.keyboards import main_menu


def _texts(markup):
    return [button.text for row in markup.keyboard for button in row]


class TestAdminPanelButton(unittest.TestCase):
    def test_button_hidden_without_webapp_url(self):
        with patch.object(main_menu.settings, "WEBAPP_URL", ""):
            self.assertNotIn(main_menu.ADMIN_PANEL_BUTTON, _texts(main_menu.admin_main_menu()))

    def test_button_shown_with_webapp_url(self):
        with patch.object(main_menu.settings, "WEBAPP_URL", "https://panel.example.com"):
            self.assertIn(main_menu.ADMIN_PANEL_BUTTON, _texts(main_menu.admin_main_menu()))

    def test_handler_sends_web_app_button(self):
        message = MagicMock()
        message.answer = AsyncMock()
        with patch.object(admin_handlers.settings, "WEBAPP_URL", "https://panel.example.com"):
            asyncio.run(admin_handlers.admin_open_panel(message))
        markup = message.answer.call_args.kwargs["reply_markup"]
        self.assertEqual(markup.inline_keyboard[0][0].web_app.url, "https://panel.example.com")


if __name__ == "__main__":
    unittest.main()
