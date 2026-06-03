import asyncio
import hashlib
import logging

import httpx
from bs4 import BeautifulSoup

from config.settings import SETTINGS
from core.database import Database
from core.entity_extractor import extract_entities

logger = logging.getLogger(__name__)


class DarknetCollector:
    def __init__(self, db: Database):
        self.db = db

    async def _fetch_onion(self, url: str) -> str | None:
        transport = httpx.AsyncHTTPTransport(
            proxy=SETTINGS.dn_tor_proxy, retries=2)
        async with httpx.AsyncClient(transport=transport, timeout=60) as c:
            try:
                r = await c.get(url, headers={"User-Agent": "Mozilla/5.0"})
                r.raise_for_status()
                return r.text
            except Exception as e:
                logger.error("Darknet error %s: %s", url, e)
                return None

    async def scrape_site(self, site_cfg: dict):
        url = site_cfg["url"]
        logger.info("Scraping onion: %s", url)
        html = await self._fetch_onion(url)
        if not html:
            return

        soup = BeautifulSoup(html, "lxml")
        sel = site_cfg.get("selectors", {})
        title_sel = sel.get("post_title", "h2 a")
        content_sel = sel.get("post_content", "div.content")

        for tag in soup.select(title_sel):
            title = tag.get_text(strip=True)
            link = tag.get("href", "")
            full_link = link if "http" in link else url.rstrip("/") + "/" + link.lstrip("/")

            combined = title
            if content_sel:
                content_tag = soup.select_one(content_sel) or tag.find_parent().select_one(content_sel)
                if content_tag:
                    combined += " " + content_tag.get_text(strip=True)

            hash_ = hashlib.sha256(combined.encode()).hexdigest()
            self.db.insert_event(
                source_type="darknet",
                source_name=site_cfg["name"],
                raw_text=combined,
                url=full_link,
                hash_=hash_,
            )

            entities = extract_entities(combined)
            entity_ids = []
            for ent in entities:
                eid = self.db.upsert_entity(ent["type"], ent["value"])
                entity_ids.append(eid)
            for i in range(len(entity_ids)):
                for j in range(i + 1, len(entity_ids)):
                    self.db.upsert_link(entity_ids[i], entity_ids[j])

    async def run_once(self):
        for site in SETTINGS.dn_onion_sites:
            await self.scrape_site(site)

    async def run_loop(self):
        while True:
            await self.run_once()
            await asyncio.sleep(SETTINGS.dn_scrape_interval * 60)
