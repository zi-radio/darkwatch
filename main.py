import asyncio
import logging
import signal
import sys
import threading

from config.settings import SETTINGS
from core.database import Database
from core.alerting import AlertManager
from core.analyzer import Analyzer
from collectors.telegram_collector import TelegramCollector
from collectors.clearnet_collector import ClearnetCollector
from collectors.darknet_collector import DarknetCollector
from collectors.crypto_collector import CryptoCollector

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/darkwatch.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger("darkwatch")


async def main():
    db = Database(SETTINGS.db_path)
    alert_mgr = AlertManager(db)
    analyzer = Analyzer(db)

    collectors = []

    # Telegram
    if SETTINGS.tg_api_id and SETTINGS.tg_channels:
        tg = TelegramCollector(db)
        collectors.append(("telegram", tg.start()))
        logger.info("Telegram collector enabled")
    else:
        logger.info("Telegram collector disabled (no credentials)")

    # Clearnet
    if SETTINGS.cl_forums:
        cl = ClearnetCollector(db)
        collectors.append(("clearnet", cl.run_loop()))
        logger.info("Clearnet collector enabled")
    else:
        logger.info("Clearnet collector disabled (no forums)")

    # Darknet
    if SETTINGS.dn_onion_sites:
        dn = DarknetCollector(db)
        collectors.append(("darknet", dn.run_loop()))
        logger.info("Darknet collector enabled")
    else:
        logger.info("Darknet collector disabled (no onion sites)")

    # Crypto
    if SETTINGS.cr_watch_addresses:
        cr = CryptoCollector(db)
        collectors.append(("crypto", cr.run_loop()))
        logger.info("Crypto collector enabled")
    else:
        logger.info("Crypto collector disabled (no watch addresses)")

    # Alerting always on
    collectors.append(("alerting", alert_mgr.run_loop()))

    # Periodic analysis
    async def analysis_loop():
        while True:
            await asyncio.sleep(300)  # every 5 min
            analyzer.run_analysis()

    collectors.append(("analysis", analysis_loop()))
    logger.info("Periodic analysis enabled (every 5 min)")

    # Start web server in a thread
    def start_web():
        from web.app import run_server
        run_server()

    web_thread = threading.Thread(target=start_web, daemon=True)
    web_thread.start()
    logger.info("Web dashboard starting on http://%s:%d", SETTINGS.web_host, SETTINGS.web_port)

    tasks = [asyncio.create_task(coro, name=name) for name, coro in collectors]
    stop = asyncio.Future()

    def shutdown():
        if not stop.done():
            stop.set_result(None)

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, shutdown)
        except NotImplementedError:
            pass

    if sys.platform == "win32":
        try:
            loop.add_signal_handler(signal.SIGBREAK, shutdown)
        except NotImplementedError:
            pass

    await stop
    logger.info("Shutting down...")
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    db.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
