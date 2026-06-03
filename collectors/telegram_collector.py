import asyncio
import hashlib
import logging
import re

from telethon import TelegramClient, events

from config.settings import SETTINGS
from core.database import Database
from core.entity_extractor import extract_entities, calculate_risk

logger = logging.getLogger(__name__)

KEYWORD_PATTERNS = {
    "has_drop_kw": re.compile("|".join(re.escape(k) for k in SETTINGS.kw_drop), re.IGNORECASE),
    "has_leak_kw": re.compile("|".join(re.escape(k) for k in SETTINGS.kw_leak), re.IGNORECASE),
    "has_crypto_kw": re.compile("|".join(re.escape(k) for k in SETTINGS.kw_crypto), re.IGNORECASE),
    "has_org": re.compile("|".join(re.escape(o) for o in SETTINGS.target_orgs), re.IGNORECASE),
}


class TelegramCollector:
    def __init__(self, db: Database):
        self.db = db
        self.client = TelegramClient(
            SETTINGS.tg_session_file,
            SETTINGS.tg_api_id,
            SETTINGS.tg_api_hash,
        )

    async def start(self):
        await self.client.start(phone=SETTINGS.tg_phone)
        me = await self.client.get_me()
        logger.info("TG auth as %s", me.phone)

        for ch in SETTINGS.tg_channels:
            try:
                entity = await self.client.get_entity(ch["link"])
                await self.client(events.NewMessage(chats=entity))
                logger.info("TG subscribed: %s", ch.get("name", ch["link"]))
            except Exception as e:
                logger.error("TG subscribe fail %s: %s", ch.get("name"), e)

        @self.client.on(events.NewMessage)
        async def handler(event):
            raw = event.raw_text
            if not raw:
                return

            hash_ = hashlib.sha256(raw.encode()).hexdigest()
            row_id = self.db.insert_event(
                source_type="telegram",
                source_name=event.chat.title if event.chat else "unknown",
                raw_text=raw,
                url=f"https://t.me/{getattr(event.chat, 'username', 'c')}/{event.id}",
                author=str(event.sender_id),
                hash_=hash_,
            )
            if row_id is None:
                return

            entities = extract_entities(raw)
            if not entities:
                return

            context = {k: bool(p.search(raw)) for k, p in KEYWORD_PATTERNS.items()}
            entity_ids = []
            for ent in entities:
                risk = calculate_risk(ent["type"], context)
                eid = self.db.upsert_entity(ent["type"], ent["value"])
                entity_ids.append(eid)

            for i in range(len(entity_ids)):
                for j in range(i + 1, len(entity_ids)):
                    self.db.upsert_link(entity_ids[i], entity_ids[j])

            if any(context.values()):
                for eid, ent in zip(entity_ids, entities):
                    if context.get("has_drop_kw") and ent["type"] in ("phone", "card"):
                        self.db.insert_alert(
                            eid, "critical",
                            f"[Telegram:{event.chat.title}] Дроп-схема: {ent['value']}",
                        )
                    elif context.get("has_leak_kw") and ent["type"] in ("iin", "email", "phone"):
                        self.db.insert_alert(
                            eid, "high",
                            f"[Telegram:{event.chat.title}] Утечка: {ent['value']}",
                        )
                    elif context.get("has_crypto_kw") and ent["type"] in ("btc", "eth", "trc20"):
                        self.db.insert_alert(
                            eid, "high",
                            f"[Telegram:{event.chat.title}] Крипто: {ent['value']}",
                        )

                logger.info("TG alert: %s entities in %s", len(entities), event.chat.title)

        logger.info("TG collector running...")
        await self.client.run_until_disconnected()
