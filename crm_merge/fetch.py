"""Page through the CRM and 1C endpoints."""

import json
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import List

CRM_URL = "https://test.ooobs.ru/api/v3/crm"
ERP_URL = "https://test.ooobs.ru/api/v3/erp"
_TIMEOUT_SECONDS = 20.0


def fetch_collection(base_url: str, token: str) -> List[object]:
    first = _get_page(base_url, token, 1)
    total_pages = _positive_int(first.get("total_pages"), "total_pages")
    total = _positive_int(first.get("total"), "total", allow_zero=True)
    pages = [first]
    if total_pages > 1:
        workers = min(8, total_pages - 1)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            rest = pool.map(
                lambda page: _get_page(base_url, token, page),
                range(2, total_pages + 1),
            )
            pages.extend(rest)
    items: List[object] = []
    for page in pages:
        batch = page.get("items")
        if not isinstance(batch, list):
            raise ValueError(f"{base_url} items must be a list")
        items.extend(batch)
    if len(items) != total:
        raise ValueError(f"{base_url} returned {len(items)} rows, total={total}")
    return items


def _get_page(base_url: str, token: str, page: int) -> dict:
    url = f"{base_url}?page={page}"
    request = urllib.request.Request(
        url,
        headers={
            "X-Auth-Token": token,
            "Accept": "application/json",
            "User-Agent": "crm-erp-client-merge/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"upstream {exc.code} for {base_url} page {page}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"upstream unreachable for {base_url} page {page}") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{base_url} page {page} must be a JSON object")
    return payload


def _positive_int(value: object, field: str, allow_zero: bool = False) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an integer")
    if value < 0 or (value == 0 and not allow_zero):
        raise ValueError(f"{field} is out of range")
    return value
