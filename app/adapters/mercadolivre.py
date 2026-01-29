from dataclasses import dataclass
from typing import List, Optional
import time
import random
import requests

MAX_RESULTS = 50

@dataclass
class Product:
    store: str
    title: str
    price: float
    original_price: Optional[float]
    permalink: str


DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
    "Connection": "keep-alive",
}

def search(segment: Optional[str], limit: int = MAX_RESULTS) -> List[Product]:
    q = (segment or "").strip()
    url = "https://api.mercadolibre.com/sites/MLB/search"
    params = {"q": q, "limit": limit}

    # retry simples (p/ 403/429/5xx)
    last_exc = None
    for attempt in range(1, 4):
        try:
            r = requests.get(url, params=params, headers=DEFAULT_HEADERS, timeout=20)

            # Alguns WAFs devolvem HTML. Garantir que é JSON ajuda no debug.
            if r.status_code == 403:
                raise requests.HTTPError(f"403 Forbidden (WAF/bloqueio). Body: {r.text[:200]}", response=r)

            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"{r.status_code} transient. Body: {r.text[:200]}", response=r)

            r.raise_for_status()
            data = r.json()
            break
        except Exception as e:
            last_exc = e
            # backoff com jitter
            time.sleep((attempt * 0.8) + random.random() * 0.5)
    else:
        # se falhar todas, sobe uma exceção mais amigável
        raise RuntimeError(f"Falha ao consultar Mercado Livre após retries: {last_exc}")

    products: List[Product] = []
    for it in data.get("results", [])[:limit]:
        price = it.get("price")
        original = it.get("original_price")
        title = it.get("title") or "(sem título)"
        permalink = it.get("permalink") or ""

        if price is None:
            continue

        products.append(
            Product(
                store="mercadolivre",
                title=title,
                price=float(price),
                original_price=float(original) if original is not None else None,
                permalink=permalink,
            )
        )

    offers = [p for p in products if p.original_price and p.original_price > p.price]
    non_offers = [p for p in products if p not in offers]

    def discount_pct(p: Product) -> float:
        if not p.original_price or p.original_price <= 0:
            return 0.0
        return (p.original_price - p.price) / p.original_price

    offers.sort(key=discount_pct, reverse=True)
    return (offers + non_offers)[:limit]
