import sys
sys.path.insert(0, ".")

print("=== Testing imports ===")
import yaml, networkx, telethon, httpx, bs4, lxml, requests, playwright, fastapi, uvicorn, jinja2, schedule, regex, web3
print("Core libs OK")

from config.settings import SETTINGS
from config.entity_patterns import extract_entities as entity_patterns_extract
print("Config OK")

from core.database import Database
from core.entity_extractor import extract_entities, calculate_risk
from core.graph_builder import GraphBuilder
from core.analyzer import Analyzer
from core.alerting import AlertManager
print("Core modules OK")

from collectors.telegram_collector import TelegramCollector
from collectors.clearnet_collector import ClearnetCollector
from collectors.darknet_collector import DarknetCollector
from collectors.crypto_collector import CryptoCollector
print("Collectors OK")

from web.app import app
print("Web app OK")

print("\n=== Testing entity extraction ===")
test = "+7 777 123 45 67, ИИН 890123456789, 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa, @telegram_nick, 0x742d35Cc6634C0532925a3b844Bc8e8f9b4f5c6b"
entities = extract_entities(test)
print(f"Extracted {len(entities)} entities:")
for e in entities:
    print(f"  [{e['type']}] {e['value']}")

print("\n=== Testing database ===")
db = Database(":memory:")
eid1 = db.upsert_entity("phone", "+77771234567")
eid2 = db.upsert_entity("btc", "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")
db.upsert_link(eid1, eid2)
data = db.get_graph_data()
print(f"Graph: {len(data['nodes'])} nodes, {len(data['edges'])} edges")
db.close()

print("\n=== ALL CHECKS PASSED ===")
