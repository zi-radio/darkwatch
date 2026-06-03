import networkx as nx
from core.database import Database


class GraphBuilder:
    def __init__(self, db: Database):
        self.db = db

    def build_graph(self) -> nx.Graph:
        G = nx.Graph()
        data = self.db.get_graph_data()
        for n in data["nodes"]:
            G.add_node(
                n["id"],
                label=n["entity_value"],
                type=n["entity_type"],
                risk=n["risk_score"],
            )
        for e in data["edges"]:
            G.add_edge(
                e["entity_a_id"],
                e["entity_b_id"],
                weight=e["weight"],
                link_type=e["link_type"],
            )
        return G

    def find_connected_components(self, G: nx.Graph = None) -> list[set]:
        if G is None:
            G = self.build_graph()
        return list(nx.connected_components(G))

    def suggest_alerts(self):
        G = self.build_graph()
        alerts = []

        for comp in nx.connected_components(G):
            sub = G.subgraph(comp)
            entities = [sub.nodes[n] for n in sub.nodes]

            types = {e["type"] for e in entities}
            risk_scores = [e["risk"] for e in entities]

            # Alert: phone + btc in same component
            if {"phone", "btc"} <= types or {"phone", "trc20"} <= types:
                avg_risk = sum(risk_scores) / len(risk_scores)
                if avg_risk > 3.0:
                    vals = [e["label"] for e in entities]
                    alerts.append({
                        "severity": "critical",
                        "message": (
                            f"Связка телефон + криптокошелёк: "
                            f"{', '.join(vals[:6])}..."
                        ),
                    })

            # Alert: iin/card in graph
            if "iin" in types or "card" in types:
                vals = [e["label"] for e in entities if e["type"] in ("iin", "card")]
                alerts.append({
                    "severity": "high",
                    "message": f"Обнаружены ИИН/карты в графе связей: {', '.join(vals[:4])}",
                })

        return alerts
