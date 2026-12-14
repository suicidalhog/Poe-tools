"""Bounded session-only memo for local catalog searches (no payload retention)."""
from collections import OrderedDict
from sys import getsizeof


class SearchMemo:
    """Call under the owning Cache lock. Store immutable result rows only.

    The weight is the shallow size of the retained tuple/string graph, plus
    conservative per-entry overhead; it is not a process-RSS measurement.
    """
    def __init__(self, max_entries=16, max_bytes=256 * 1024):
        self.max_entries = max_entries
        self.max_bytes = max_bytes
        self.entries = OrderedDict()
        self.bytes = 0

    def discard(self, key):
        entry = self.entries.pop(key, None)
        if entry is not None:
            self.bytes -= entry[2]

    def invalidate(self, url):
        for key in list(self.entries):
            if key[0] == url:
                self.discard(key)

    def get(self, key, signature):
        entry = self.entries.get(key)
        if entry is None:
            return None
        if signature is None or entry[0] != signature:
            self.discard(key)
            return None
        self.entries.move_to_end(key)
        return entry[1]

    def put(self, key, signature, result):
        self.discard(key)
        fetched, rows = result
        # All leaves are immutable scalar values; never store the full catalog.
        weight = (256 + getsizeof(key) + sum(map(getsizeof, key))
                  + getsizeof(signature) + sum(map(getsizeof, signature))
                  + getsizeof(result) + getsizeof(fetched) + getsizeof(rows)
                  + sum(getsizeof(row) + sum(map(getsizeof, row)) for row in rows))
        if weight > self.max_bytes or self.max_entries <= 0:
            return
        while self.entries and (len(self.entries) >= self.max_entries
                                or self.bytes + weight > self.max_bytes):
            self.discard(next(iter(self.entries)))
        self.entries[key] = (signature, result, weight)
        self.bytes += weight
