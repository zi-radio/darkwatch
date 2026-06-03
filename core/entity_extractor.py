from config.entity_patterns import extract_entities as _extract

SEVERITY_WEIGHTS = {
    "iin": 2.0,
    "card": 3.0,
    "phone": 1.5,
    "btc": 2.0,
    "eth": 2.0,
    "trc20": 2.5,
    "sol": 2.0,
    "email": 1.0,
    "telegram": 1.0,
    "onion": 2.5,
}


def extract_entities(text: str) -> list[dict]:
    return _extract(text)


def calculate_risk(entity_type: str, context_matches: dict = None) -> float:
    base = SEVERITY_WEIGHTS.get(entity_type, 0.5)
    if context_matches:
        if context_matches.get("has_drop_kw"):
            base += 3.0
        if context_matches.get("has_leak_kw"):
            base += 2.0
        if context_matches.get("has_org"):
            base += 2.0
        if context_matches.get("has_crypto_kw"):
            base += 1.5
    return min(10.0, base)
