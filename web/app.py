import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from config.settings import SETTINGS
from core.database import Database
from core.graph_builder import GraphBuilder
from core.analyzer import Analyzer

logger = logging.getLogger(__name__)

db = Database(SETTINGS.db_path)
graph_builder = GraphBuilder(db)
analyzer = Analyzer(db)

app = FastAPI(title="DarkWatch")

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=str(HERE / "templates"))


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/api/stats")
async def stats():
    return JSONResponse(analyzer.get_stats())


@app.get("/api/graph")
async def graph():
    G = graph_builder.build_graph()
    nodes = []
    for nid, attrs in G.nodes(data=True):
        nodes.append({
            "id": nid,
            "label": attrs.get("label", str(nid)),
            "group": attrs.get("type", "unknown"),
            "value": min(30, max(5, attrs.get("risk", 1) * 3)),
            "title": f"{attrs.get('type')}: {attrs.get('label')} (risk: {attrs.get('risk', 0):.1f})",
        })
    edges = []
    for a, b, attrs in G.edges(data=True):
        edges.append({
            "from": a,
            "to": b,
            "value": min(10, attrs.get("weight", 1)),
            "title": f"weight: {attrs.get('weight', 1)}",
        })
    return JSONResponse({"nodes": nodes, "edges": edges})


@app.get("/api/entities/{query}")
async def search_entities(query: str):
    results = db.search_entities(query)
    return JSONResponse([dict(r) for r in results])


@app.get("/api/alerts")
async def get_alerts():
    return JSONResponse([dict(a) for a in db.get_unnotified_alerts()])


def run_server():
    import uvicorn
    uvicorn.run(app, host=SETTINGS.web_host, port=SETTINGS.web_port, log_level="info")
