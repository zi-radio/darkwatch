import asyncio
import hashlib
import logging

import httpx

from config.settings import SETTINGS
from core.database import Database

logger = logging.getLogger(__name__)

ETHERSCAN_TX = "https://api.etherscan.io/api?module=account&action=txlist&address={addr}&sort=desc&apikey={key}"
TRONGRID_TX = "https://api.trongrid.io/v1/accounts/{addr}/transactions"


class CryptoCollector:
    def __init__(self, db: Database):
        self.db = db
        self._watch = SETTINGS.cr_watch_addresses

    async def check_etherscan(self, address: str):
        if not SETTINGS.cr_etherscan_key:
            return
        url = ETHERSCAN_TX.format(addr=address, key=SETTINGS.cr_etherscan_key)
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(url)
                data = r.json()
                if data.get("status") == "1" and data.get("result"):
                    txs = data["result"][:5]
                    for tx in txs:
                        val = float(tx.get("value", 0)) / 1e18
                        if val > 0.1:
                            hash_ = hashlib.sha256(str(tx["hash"]).encode()).hexdigest()
                            self.db.insert_event(
                                source_type="crypto_eth",
                                source_name="Etherscan",
                                raw_text=f"{tx['hash']} {val} ETH from {tx['from']} to {tx['to']}",
                                url=f"https://etherscan.io/tx/{tx['hash']}",
                                hash_=hash_,
                            )
                            msg = f"Крупная ETH-транзакция {val} ETH с {address}"
                            eid = self.db.upsert_entity("eth", address)
                            self.db.insert_alert(eid, "medium", msg)
        except Exception as e:
            logger.error("Etherscan error: %s", e)

    async def check_trongrid(self, address: str):
        url = TRONGRID_TX.format(addr=address)
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r = await c.get(url)
                data = r.json()
                if "data" in data:
                    for tx in data["data"][:5]:
                        hash_ = hashlib.sha256(str(tx.get("txID", "")).encode()).hexdigest()
                        self.db.insert_event(
                            source_type="crypto_trc20",
                            source_name="Trongrid",
                            raw_text=f"TRC20 TX from {address}",
                            url=f"https://tronscan.org/#/transaction/{tx.get('txID')}",
                            hash_=hash_,
                        )
        except Exception as e:
            logger.error("Trongrid error: %s", e)

    async def run_once(self):
        for addr in self._watch:
            await self.check_etherscan(addr)
            await self.check_trongrid(addr)
            await asyncio.sleep(2)

    async def run_loop(self):
        if not self._watch:
            logger.info("No crypto addresses to watch")
            return
        while True:
            await self.run_once()
            await asyncio.sleep(SETTINGS.cr_scan_interval * 60)
