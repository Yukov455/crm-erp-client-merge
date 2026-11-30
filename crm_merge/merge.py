"""Build the public client payload from raw CRM and ERP pages."""

from typing import Dict, Iterable, List, Sequence, Tuple

from .cluster import cluster_records, find_service_contacts
from .records import Record, parse_crm, parse_erp

_SOURCE_ORDER = ("crm", "erp")
MIN_CLIENT_AMOUNT = 200


def merge_clients(crm_items: Sequence[object], erp_items: Sequence[object]) -> Dict[str, object]:
    parsed = [parse_crm(item) for item in crm_items]
    parsed.extend(parse_erp(item) for item in erp_items)
    kept: List[Record] = []
    dropped = 0
    for record in parsed:
        if record.is_spam or not record.has_contact:
            dropped += 1
            continue
        kept.append(record)

    blocked = find_service_contacts(kept)
    clusters = cluster_records(kept, blocked)
    included = _clusters_at_or_above_minimum(kept, clusters)
    clients = [_render_client(kept, members, blocked) for members in included]
    clients.sort(key=lambda client: (client["name"], client["phones"], client["emails"]))
    return {
        "clients": clients,
        "stats": {
            "crm_fetched": len(crm_items),
            "erp_fetched": len(erp_items),
            "records_dropped": dropped,
            "duplicates_merged": len(kept) - len(clusters),
            "unique_clients": len(clients),
        },
    }


def _clusters_at_or_above_minimum(
    records: Sequence[Record], clusters: Sequence[Iterable[int]]
) -> Tuple[Iterable[int], ...]:
    included: List[Iterable[int]] = []
    for members in clusters:
        if _merged_amount(records, members) < MIN_CLIENT_AMOUNT:
            continue
        included.append(members)
    return tuple(included)


def _merged_amount(records: Sequence[Record], members: Iterable[int]) -> int:
    return sum(records[index].amount for index in members)


def _render_client(
    records: Sequence[Record], members: Iterable[int], blocked: frozenset
) -> Dict[str, object]:
    group = [records[index] for index in members]
    latest = max(group, key=lambda record: (record.updated_at, record.source, record.record_id))
    phones = sorted({phone for record in group for phone in record.phones if phone not in blocked})
    emails = sorted({email for record in group for email in record.emails if email not in blocked})
    sources = [source for source in _SOURCE_ORDER if any(record.source == source for record in group)]
    return {
        "name": latest.name,
        "phones": phones,
        "emails": emails,
        "amount": _merged_amount(records, members),
        "sources": sources,
    }
