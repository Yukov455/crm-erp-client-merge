"""Live merge used by the HTTP server and the static publisher."""

import os
from typing import Dict

from .fetch import CRM_URL, ERP_URL, fetch_collection
from .merge import merge_clients

TOKEN_ENV = "OOOBS_TOKEN"


def load_token() -> str:
    token = os.environ.get(TOKEN_ENV, "").strip()
    if not token:
        raise RuntimeError(f"{TOKEN_ENV} is not set")
    return token


def build_live_result(token: str) -> Dict[str, object]:
    crm_items = fetch_collection(CRM_URL, token)
    erp_items = fetch_collection(ERP_URL, token)
    return merge_clients(crm_items, erp_items)
