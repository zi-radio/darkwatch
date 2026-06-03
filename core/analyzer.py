import logging
from core.database import Database
from core.graph_builder import GraphBuilder

logger = logging.getLogger(__name__)


class Analyzer:
    def __init__(self, db: Database):
        self.db = db
        self.graph_builder = GraphBuilder(db)

    def run_analysis(self) -> list[dict]:
        alerts = self.graph_builder.suggest_alerts()
        for a in alerts:
            self.db.insert_alert(0, a["severity"], a["message"])
        logger.info("Analysis: %d new graph-based alerts", len(alerts))
        return alerts

    def get_stats(self) -> dict:
        data = self.db.get_graph_data()
        return {
            "total_entities": len(data["nodes"]),
            "total_links": len(data["edges"]),
            "entity_types": self._type_distribution(data["nodes"]),
            "top_risk": sorted(data["nodes"], key=lambda n: n["risk_score"], reverse=True)[:10],
        }

    def _type_distribution(self, nodes: list) -> dict:
        dist = {}
        for n in nodes:
            t = n["entity_type"]
            dist[t] = dist.get(t, 0) + 1
        return dist
