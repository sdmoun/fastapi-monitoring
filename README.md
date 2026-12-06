# Supervision d'une application FastAPI avec Prometheus et Grafana

Projet DevOps, sujet 7 : supervision et visualisation des performances d'une application.

## Architecture

```
            scrape /metrics (5 s)
 FastAPI  <-----------------------  Prometheus  <---- requêtes PromQL ----  Grafana
 :8000                              :9090                                    :3000
                                       |
 node-exporter  <----------------------+   (métriques CPU / RAM de la machine)
 :9100                                 |
                                       +-- règles d'alerte (alert_rules.yml)
```

| Composant | Rôle |
|---|---|
| **FastAPI** | Application supervisée. Expose `/metrics` au format Prometheus. |
| **Prometheus** | Collecte les métriques toutes les 5 s, les stocke, évalue les alertes. |
| **node-exporter** | Fournit les métriques système (CPU, mémoire, disque). |
| **Grafana** | Affiche les métriques dans un tableau de bord. Source de données et dashboard sont provisionnés automatiquement. |

## Structure du dépôt

```
app/main.py                         API FastAPI + métriques
tests/test_main.py                  Tests pytest
Dockerfile                          Image de l'application
docker-compose.yml                  Stack complète (4 services)
prometheus/prometheus.yml           Cibles à superviser
prometheus/alert_rules.yml          Alertes : app down, erreurs > 5 %, latence p95 > 1 s
grafana/provisioning/               Source Prometheus + chargement auto du dashboard
grafana/dashboards/                 Dashboard "FastAPI - Supervision" (JSON)
scripts/generate_traffic.py         Générateur de trafic pour les tests
.github/workflows/ci.yml            CI : tests + validation de la stack
```

## Lancement

Prérequis : Docker et Docker Compose.

```bash
docker compose up -d --build
docker compose ps
```

| Service | URL | Identifiants |
|---|---|---|
| API (Swagger) | http://localhost:8000/docs | – |
| Métriques brutes | http://localhost:8000/metrics | – |
| Prometheus | http://localhost:9090 | – |
| Grafana | http://localhost:3000 | admin / admin |

## Tests

```bash
# Tests unitaires
pip install -r requirements.txt
pytest -v

# Générer du trafic pour remplir les graphiques
python scripts/generate_traffic.py --duration 180

# Déclencher l'alerte HighErrorRate (≈ 30 % d'erreurs)
python scripts/generate_traffic.py --mode errors --duration 180

# Déclencher l'alerte HighLatencyP95
python scripts/generate_traffic.py --mode slow --duration 180

# Déclencher l'alerte FastAPIDown
docker compose stop app      # attendre ~30 s, puis : docker compose start app
```

## Métriques exposées

| Métrique | Type | Description |
|---|---|---|
| `http_requests_total{handler,method,status}` | Counter | Nombre de requêtes HTTP |
| `http_request_duration_seconds_bucket` | Histogram | Latence des requêtes |
| `app_items_created_total` | Counter | Items créés |
| `app_items_deleted_total` | Counter | Items supprimés |
| `app_items_in_store` | Gauge | Items actuellement stockés |
| `app_item_price` | Histogram | Distribution des prix |
| `process_resident_memory_bytes` | Gauge | Mémoire du processus Python |

## Requêtes PromQL utiles

```promql
# Débit total (requêtes/s)
sum(rate(http_requests_total{job="fastapi"}[1m]))

# Taux d'erreur 5xx
sum(rate(http_requests_total{job="fastapi",status=~"5.."}[1m]))
  / sum(rate(http_requests_total{job="fastapi"}[1m]))

# Latence p95
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{job="fastapi"}[1m])))
```

## Arrêt

```bash
docker compose down        # garde les données
docker compose down -v     # supprime aussi les volumes
```
