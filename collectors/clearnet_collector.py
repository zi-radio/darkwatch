import asyncio
import hashlib
import logging
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from config.settings import SETTINGS
from core.database import Database
from core.entity_extractor import extract_entities

logger = logging.getLogger(__name__)


class ClearnetCollector:
    def __init__(self, db: Database):
        self.db = db
        self._client = None

    async def _get_client(self):
        if self._client is not None:
            return self._client
        if SETTINGS.cl_use_playwright:
            from playwright.async_api import async_playwright
            p = await async_playwright().start()
            browser = await p.chromium.launch(headless=True)
            self._client = await browser.new_page()
        else:
            import httpx
            self._client = httpx.AsyncClient(timeout=30)
        return self._client

    async def _fetch(self, url: str) -> str:
        client = await self._get_client()
        if SETTINGS.cl_use_playwright:
            await client.goto(url, wait_until="domcontentloaded")
            return await client.content()
        else:
            resp = await client.get(url)
            return resp.text

    async def scrape_forum(self, forum_cfg: dict):
        base = forum_cfg["url"]
        sel = forum_cfg["selectors"]
        for section in forum_cfg.get("sections", []):
            url = urljoin(base, section)
            try:
                html = await self._fetch(url)
            except Exception as e:
                logger.error("Clearnet fetch error %s: %s", url, e)
                continue

            soup = BeautifulSoup(html, "lxml")
            for tag in soup.select(sel.get("thread_title", "a")):
                title = tag.get_text(strip=True)
                link = tag.get("href", "")
                if not title:
                    continue
                full_link = urljoin(base, link) if link else url

                raw = f"{title} | {full_link}"
                hash_ = hashlib.sha256(raw.encode()).hexdigest()
                self.db.insert_event(
                    source_type="clearnet",
                    source_name=forum_cfg["name"],
                    raw_text=title,
                    url=full_link,
                    hash_=hash_,
                )

                entities = extract_entities(title)
                entity_ids = []
                for ent in entities:
                    eid = self.db.upsert_entity(ent["type"], ent["value"])
                    entity_ids.append(eid)
                for i in range(len(entity_ids)):
                    for j in range(i + 1, len(entity_ids)):
                        self.db.upsert_link(entity_ids[i], entity_ids[j])

    async def run_once(self):
        for forum in SETTINGS.cl_forums:
            await self.scrape_forum(forum)

    async def run_loop(self):
        while True:
            await self.run_once()
            await asyncio.sleep(SETTINGS.cl_scrape_interval * 60)
