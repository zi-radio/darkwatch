import re

ENTITY_PATTERNS = {
    "phone_kz": re.compile(
        r"(?:\+?7|8)[\s\-]?\(?\d{3}\)?[\s\-]?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}"
    ),
    "iin": re.compile(r"\b\d{12}\b"),
    "bin": re.compile(r"\b\d{10}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "btc_wallet": re.compile(r"\b[13][a-km-zA-HJ-NP-Z1-9]{25,34}\b"),
    "eth_wallet": re.compile(r"\b0x[a-fA-F0-9]{40}\b"),
    "trc20_wallet": re.compile(r"\bT[A-Za-z1-9]{33}\b"),
    "sol_wallet": re.compile(r"\b[1-9A-HJ-NP-Za-km-z]{32,44}\b"),
    "card_number": re.compile(r"\b(?:\d{4}[\s\-]?){3}\d{4}\b"),
    "telegram_nick": re.compile(r"@\w{5,32}\b"),
    "username": re.compile(r"\b[A-Za-z0-9_]{4,30}\b"),
    "url": re.compile(r"https?://[^\s<>\"']+|(?:www\.)[^\s<>\"']+"),
    "onion_url": re.compile(r"\b[a-z2-7]{16,56}\.onion\b"),
    "ip_address": re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
}


ENTITY_LABELS = {
    "phone_kz": "phone",
    "iin": "iin",
    "bin": "bin",
    "email": "email",
    "btc_wallet": "btc",
    "eth_wallet": "eth",
    "trc20_wallet": "trc20",
    "sol_wallet": "sol",
    "card_number": "card",
    "telegram_nick": "telegram",
    "username": "username",
    "url": "url",
    "onion_url": "onion",
    "ip_address": "ip",
}


def extract_entities(text: str) -> list[dict]:
    entities = []
    seen = set()
    for key, pat in ENTITY_PATTERNS.items():
        for match in pat.finditer(text):
            value = match.group().strip()
            if value in seen:
                continue
            seen.add(value)
            entities.append({
                "type": ENTITY_LABELS.get(key, key),
                "value": value,
                "start": match.start(),
                "end": match.end(),
            })
    return entities
