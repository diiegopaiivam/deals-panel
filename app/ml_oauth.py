import json
import os
import time
from typing import Optional, Dict
import requests

TOKENS_FILE = os.getenv("ML_TOKENS_FILE", "/app/data/ml_tokens.json")

ML_CLIENT_ID = os.getenv("ML_CLIENT_ID", "")
ML_CLIENT_SECRET = os.getenv("ML_CLIENT_SECRET", "")
ML_REDIRECT_URI = os.getenv("ML_REDIRECT_URI", "http://localhost:8000/auth/ml/callback")

AUTH_URL = "https://auth.mercadolivre.com.br/authorization"
TOKEN_URL = "https://api.mercadolibre.com/oauth/token"

def _load_tokens() -> Dict:
    if not os.path.exists(TOKENS_FILE):
        return {}
    with open(TOKENS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def _save_tokens(data: Dict) -> None:
    os.makedirs(os.path.dirname(TOKENS_FILE), exist_ok=True)
    with open(TOKENS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def build_auth_url(state: str = "deals-panel") -> str:
    # scope offline_access => refresh token
    return (
        f"{AUTH_URL}"
        f"?response_type=code"
        f"&client_id={ML_CLIENT_ID}"
        f"&redirect_uri={ML_REDIRECT_URI}"
        f"&state={state}"
        f"&scope=offline_access%20read"
    )

def exchange_code_for_token(code: str) -> Dict:
    payload = {
        "grant_type": "authorization_code",
        "client_id": ML_CLIENT_ID,
        "client_secret": ML_CLIENT_SECRET,
        "code": code,
        "redirect_uri": ML_REDIRECT_URI,
    }
    r = requests.post(TOKEN_URL, data=payload, timeout=20)
    r.raise_for_status()
    token = r.json()
    token["created_at"] = int(time.time())
    _save_tokens(token)
    return token

def refresh_access_token() -> Dict:
    t = _load_tokens()
    if not t.get("refresh_token"):
        raise RuntimeError("Sem refresh_token salvo. Faça login novamente.")
    payload = {
        "grant_type": "refresh_token",
        "client_id": ML_CLIENT_ID,
        "client_secret": ML_CLIENT_SECRET,
        "refresh_token": t["refresh_token"],
    }
    r = requests.post(TOKEN_URL, data=payload, timeout=20)
    r.raise_for_status()
    token = r.json()
    token["created_at"] = int(time.time())
    # ML pode devolver um refresh_token novo
    if "refresh_token" not in token:
        token["refresh_token"] = t["refresh_token"]
    _save_tokens(token)
    return token

def get_valid_access_token() -> str:
    t = _load_tokens()
    if not t.get("access_token"):
        raise RuntimeError("Você ainda não autenticou o Mercado Livre. Faça login.")
    expires_in = int(t.get("expires_in", 0))
    created_at = int(t.get("created_at", 0))
    now = int(time.time())

    # renova 60s antes de expirar
    if expires_in and created_at and (now >= created_at + expires_in - 60):
        t = refresh_access_token()

    return t["access_token"]
