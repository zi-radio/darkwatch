import asyncio
import logging
import threading

from config.settings import SETTINGS
from core.database import Database

logger = logging.getLogger(__name__)


class AlertManager:
    def __init__(self, db: Database):
        self.db = db
        self._tg_bot = None

    async def send_telegram(self, message: str):
        if not SETTINGS.al_telegram_bot_token or not SETTINGS.al_telegram_chat_id:
            return
        try:
            from telegram import Bot
            if self._tg_bot is None:
                self._tg_bot = Bot(token=SETTINGS.al_telegram_bot_token)
            await self._tg_bot.send_message(
                chat_id=SETTINGS.al_telegram_chat_id,
                text=f"\u26a0\ufe0f *DarkWatch Alert*\n{message}",
                parse_mode="Markdown",
            )
        except Exception as e:
            logger.error("Telegram alert failed: %s", e)

    def notify_windows(self, title: str, message: str):
        if not SETTINGS.al_enable_windows_toast:
            return
        try:
            from plyer import notification
            notification.notify(title=title, message=message, timeout=10)
        except Exception:
            pass

    async def process_alerts(self):
        alerts = self.db.get_unnotified_alerts()
        for alert in alerts:
            msg = alert["message"]
            sev = alert["severity"].upper()
            await self.send_telegram(f"[{sev}] {msg}")
            self.notify_windows(f"DarkWatch [{sev}]", msg)
            self.db.mark_notified(alert["id"])
            await asyncio.sleep(0.5)

    async def run_loop(self):
        while True:
            await self.process_alerts()
            await asyncio.sleep(15)
