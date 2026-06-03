import yaml
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def load_yaml(name: str) -> dict:
    path = BASE_DIR / "config" / name
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


class Settings:
    def __init__(self):
        cfg = load_yaml("config.yaml")

        self.target_orgs: list[str] = cfg["targets"]["organizations"]
        self.kw_drop: list[str] = cfg["targets"]["keywords_drop"]
        self.kw_leak: list[str] = cfg["targets"]["keywords_leak"]
        self.kw_crypto: list[str] = cfg["targets"]["keywords_crypto"]

        # Telegram
        tg = cfg["telegram"]
        self.tg_api_id: int = tg["api_id"]
        self.tg_api_hash: str = tg["api_hash"]
        self.tg_phone: str = tg["phone"]
        self.tg_channels: list[dict] = tg["channels"]
        self.tg_session_file: str = str(BASE_DIR / tg["session_file"])

        # Clearnet
        cl = cfg["clearnet"]
        self.cl_forums: list[dict] = cl["forums"]
        self.cl_proxy_list: list[str] = cl.get("proxy_list", [])
        self.cl_use_playwright: bool = cl.get("use_playwright", True)
        self.cl_scrape_interval: int = cl.get("scrape_interval_minutes", 30)

        # Darknet
        dn = cfg["darknet"]
        self.dn_onion_sites: list[dict] = dn["onion_sites"]
        self.dn_tor_proxy: str = dn.get("tor_proxy", "socks5://127.0.0.1:9050")
        self.dn_scrape_interval: int = dn.get("scrape_interval_minutes", 60)

        # Crypto
        cr = cfg["crypto"]
        self.cr_etherscan_key: str = cr.get("etherscan_api_key", "")
        self.cr_tron_key: str = cr.get("tron_api_key", "")
        self.cr_solana_rpc: str = cr.get("solana_rpc", "")
        self.cr_scan_interval: int = cr.get("scan_interval_minutes", 30)
        self.cr_watch_addresses: list[str] = cr.get("watch_addresses", [])

        # Database
        self.db_path: str = str(BASE_DIR / cfg["database"]["path"])

        # Alerting
        al = cfg.get("alerting", {})
        self.al_telegram_bot_token: str = al.get("telegram_bot_token", "")
        self.al_telegram_chat_id: str = al.get("telegram_chat_id", "")
        self.al_enable_windows_toast: bool = al.get("enable_windows_toast", True)

        # Web
        wb = cfg.get("web", {})
        self.web_host: str = wb.get("host", "127.0.0.1")
        self.web_port: int = wb.get("port", 8080)
        self.web_debug: bool = wb.get("debug", True)


SETTINGS = Settings()
