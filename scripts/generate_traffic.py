"""
Générateur de trafic pour alimenter les graphiques Grafana.

Usage :
    python scripts/generate_traffic.py                    # trafic normal, 120 s
    python scripts/generate_traffic.py --mode errors      # beaucoup d'erreurs 500
    python scripts/generate_traffic.py --mode slow        # beaucoup de requêtes lentes
    python scripts/generate_traffic.py --duration 300 --url http://localhost:8000
"""

import argparse
import random
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

NAMES = ["Clavier", "Souris", "Écran", "Casque", "Webcam", "Câble USB", "SSD"]


def one_request(client: httpx.Client, mode: str) -> int:
    r = random.random()
    # Probabilité d'appeler /error et /slow selon le mode choisi
    p_error = {"normal": 0.02, "errors": 0.30, "slow": 0.02}[mode]
    p_slow = {"normal": 0.05, "errors": 0.05, "slow": 0.40}[mode]

    if r < p_error:
        resp = client.get("/error")
    elif r < p_error + p_slow:
        resp = client.get("/slow")
    elif r < 0.45:
        resp = client.get("/items")
    elif r < 0.65:
        resp = client.post("/items", json={"name": random.choice(NAMES), "price": round(random.uniform(5, 500), 2)})
    elif r < 0.80:
        resp = client.get(f"/items/{random.randint(1, 50)}")  # certains renverront 404
    elif r < 0.88:
        resp = client.delete(f"/items/{random.randint(1, 50)}")
    else:
        resp = client.get("/health")
    return resp.status_code


def worker(url: str, mode: str, end: float, stats: dict) -> None:
    with httpx.Client(base_url=url, timeout=10) as client:
        while time.time() < end:
            try:
                code = one_request(client, mode)
                stats[code] = stats.get(code, 0) + 1
            except httpx.HTTPError:
                stats["échec"] = stats.get("échec", 0) + 1
            time.sleep(random.uniform(0.05, 0.2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--duration", type=int, default=120, help="durée en secondes")
    parser.add_argument("--workers", type=int, default=5, help="utilisateurs simultanés")
    parser.add_argument("--mode", choices=["normal", "errors", "slow"], default="normal")
    args = parser.parse_args()

    end = time.time() + args.duration
    stats: dict = {}
    print(f"Trafic '{args.mode}' vers {args.url} pendant {args.duration}s avec {args.workers} workers...")
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for _ in range(args.workers):
            pool.submit(worker, args.url, args.mode, end, stats)
    print("Terminé. Réponses par code HTTP :", dict(sorted(stats.items(), key=str)))


if __name__ == "__main__":
    main()
