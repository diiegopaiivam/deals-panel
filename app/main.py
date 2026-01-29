from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

import math
from typing import Any, Dict, List, Optional

from app.adapters import mercadolivre
from app.adapters.mercadolivre import Product as MLProduct

# from app.adapters import amazon_paapi

app = FastAPI()
templates = Jinja2Templates(directory="app/templates")

PAGE_SIZE = 10
MAX_RESULTS = 50

def paginate(items: List[Any], page: int) -> Dict[str, Any]:
    total = len(items)
    total_pages = max(1, math.ceil(total / PAGE_SIZE))
    page = max(1, min(page, total_pages))
    start = (page - 1) * PAGE_SIZE
    end = start + PAGE_SIZE
    return {
        "page": page,
        "page_size": PAGE_SIZE,
        "total_results": total,
        "total_pages": total_pages,
        "items": items[start:end],
    }

def to_view_model(p: Any) -> Dict[str, Any]:
    # p é dataclass Product
    d = p.__dict__.copy()
    op = d.get("original_price")
    pr = d.get("price")
    if op and pr and op > pr:
        d["discount_pct"] = round((op - pr) / op * 100, 1)
    else:
        d["discount_pct"] = None
    return d

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/search", response_class=HTMLResponse)
def search(
    request: Request,
    store: str,
    segment: Optional[str] = None,
    page: int = 1,
):
    store = store.lower().strip()

    if store == "mercadolivre":
        try:
            items = mercadolivre.search(segment, limit=MAX_RESULTS)
        except Exception as e:
            return templates.TemplateResponse(
                "index.html",
                {"request": request, "error": f"Mercado Livre bloqueou a consulta (403) ou falhou: {e}"},
            )

    elif store == "amazon":
        # items = amazon_paapi.search(segment, limit=MAX_RESULTS)
        return templates.TemplateResponse(
            "index.html",
            {
                "request": request,
                "error": "Amazon ainda não configurada. (PA-API exige credenciais e assinatura).",
            },
        )
    else:
        return templates.TemplateResponse(
            "index.html",
            {"request": request, "error": f"Loja '{store}' não suportada ainda."},
        )

    view_items = [to_view_model(p) for p in items]
    paged = paginate(view_items, page)

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "store": store,
            "segment": segment or "",
            "paged": paged,
        },
    )
