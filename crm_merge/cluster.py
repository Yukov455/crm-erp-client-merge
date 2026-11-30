"""Cluster records by personal phones and emails.

A contact that still joins 3 or more separate people after the private
contacts are linked is a shared company phone or mailbox. Raw frequency is
only a suspect list: the same person can be duplicated three times and repeat
a personal email.
"""

from typing import Dict, FrozenSet, Iterable, List, Sequence, Set, Tuple

from .records import Record

SHARED_CLIENT_THRESHOLD = 3


def index_contacts(records: Sequence[Record]) -> Dict[str, Tuple[int, ...]]:
    buckets: Dict[str, List[int]] = {}
    for index, record in enumerate(records):
        seen: Set[str] = set()
        for contact in (*record.phones, *record.emails):
            if contact in seen:
                continue
            seen.add(contact)
            buckets.setdefault(contact, []).append(index)
    return {contact: tuple(indexes) for contact, indexes in buckets.items()}


def find_service_contacts(records: Sequence[Record]) -> FrozenSet[str]:
    """Contacts that link 3+ distinct people and must not be used as identity."""
    contact_index = index_contacts(records)
    suspects = {
        contact
        for contact, indexes in contact_index.items()
        if len(indexes) >= SHARED_CLIENT_THRESHOLD
    }
    safe = set(contact_index) - suspects
    while True:
        components = _component_by_record(len(records), _groups(contact_index, safe))
        promoted = [
            contact
            for contact in suspects
            if len({components[index] for index in contact_index[contact]})
            < SHARED_CLIENT_THRESHOLD
        ]
        if not promoted:
            return frozenset(suspects)
        suspects.difference_update(promoted)
        safe.update(promoted)


def cluster_records(
    records: Sequence[Record], blocked: Iterable[str]
) -> Tuple[FrozenSet[int], ...]:
    blocked_set = set(blocked)
    contact_index = index_contacts(records)
    allowed = [contact for contact in contact_index if contact not in blocked_set]
    components = _component_by_record(len(records), _groups(contact_index, allowed))
    grouped: Dict[int, List[int]] = {}
    for index, root in components.items():
        grouped.setdefault(root, []).append(index)
    return tuple(frozenset(members) for members in grouped.values())


def _groups(
    contact_index: Dict[str, Tuple[int, ...]], allowed: Iterable[str]
) -> List[Tuple[int, ...]]:
    return [contact_index[contact] for contact in allowed if len(contact_index[contact]) > 1]


def _component_by_record(
    count: int, groups: Sequence[Sequence[int]]
) -> Dict[int, int]:
    parent = list(range(count))

    def find(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parent[right_root] = left_root

    for group in groups:
        if len(group) < 2:
            continue
        head = group[0]
        for other in group[1:]:
            union(head, other)
    return {index: find(index) for index in range(count)}
