"""
Application FastAPI de référence, instrumentée pour Prometheus.

- API CRUD simple de gestion d'items (stockage en mémoire).
- /metrics : métriques HTTP automatiques (prometheus-fastapi-instrumentator)
  + métriques métier personnalisées (prometheus_client).
- /slow et /error : endpoints de démonstration pour produire de la latence
  et des erreurs visibles dans Grafana et déclencher les alertes.
"""

import asyncio
import random

from fastapi import FastAPI, HTTPException
from prometheus_client import Counter, Gauge, Histogram
from prometheus_fastapi_instrumentator import Instrumentator, metrics
from pydantic import BaseModel, Field

app = FastAPI(title="FastAPI Monitoring Demo", version="1.0.0")

# ---------------------------------------------------------------------------
# Métriques métier personnalisées
# ---------------------------------------------------------------------------
ITEMS_CREATED = Counter(
    "app_items_created_total",
    "Nombre total d'items créés depuis le démarrage",
)
ITEMS_DELETED = Counter(
    "app_items_deleted_total",
    "Nombre total d'items supprimés depuis le démarrage",
)
ITEMS_IN_STORE = Gauge(
    "app_items_in_store",
    "Nombre d'items actuellement stockés",
)
ITEM_PRICE = Histogram(
    "app_item_price",
    "Distribution des prix des items créés",
    buckets=(1, 5, 10, 25, 50, 100, 250, 500, 1000),
)

# ---------------------------------------------------------------------------
# Instrumentation HTTP automatique (latence, nombre de requêtes, codes HTTP)
# ---------------------------------------------------------------------------
instrumentator = Instrumentator(
    should_group_status_codes=False,  # garder 200, 404, 500... au lieu de 2xx/4xx/5xx
    excluded_handlers=["/metrics"],  # ne pas mesurer le scraping lui-même
)
# Buckets de latence plus fins que ceux par défaut (0.1 / 0.5 / 1 s)
# pour que le calcul du percentile 95 soit précis dans Grafana.
instrumentator.add(
    metrics.default(
        latency_lowr_buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 5)
    )
)
instrumentator.instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)


# ---------------------------------------------------------------------------
# Modèle de données et stockage en mémoire
# ---------------------------------------------------------------------------
class ItemIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    price: float = Field(..., gt=0)
    in_stock: bool = True


class Item(ItemIn):
    id: int


items: dict[int, Item] = {}
next_id = 1


def _refresh_gauge() -> None:
    ITEMS_IN_STORE.set(len(items))


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/")
def root():
    return {"message": "FastAPI Monitoring Demo", "docs": "/docs", "metrics": "/metrics"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/items", response_model=list[Item])
def list_items():
    return list(items.values())


@app.post("/items", response_model=Item, status_code=201)
def create_item(data: ItemIn):
    global next_id
    item = Item(id=next_id, **data.model_dump())
    items[next_id] = item
    next_id += 1
    ITEMS_CREATED.inc()
    ITEM_PRICE.observe(item.price)
    _refresh_gauge()
    return item


@app.get("/items/{item_id}", response_model=Item)
def get_item(item_id: int):
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item introuvable")
    return items[item_id]


@app.put("/items/{item_id}", response_model=Item)
def update_item(item_id: int, data: ItemIn):
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item introuvable")
    items[item_id] = Item(id=item_id, **data.model_dump())
    return items[item_id]


@app.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    if item_id not in items:
        raise HTTPException(status_code=404, detail="Item introuvable")
    del items[item_id]
    ITEMS_DELETED.inc()
    _refresh_gauge()


# --- Endpoints de démonstration pour la supervision ------------------------
@app.get("/slow")
async def slow():
    """Répond après un délai aléatoire (0,2 à 2 s) pour faire monter la latence."""
    delay = random.uniform(0.2, 2.0)
    await asyncio.sleep(delay)
    return {"delay_seconds": round(delay, 3)}


@app.get("/error")
def error():
    """Renvoie toujours une erreur 500 pour tester le taux d'erreur et les alertes."""
    raise HTTPException(status_code=500, detail="Erreur simulée")
