"""Storage engine: a hand-made sorted index plus an append-only log (data.db)."""

import copy
import math
import os
import shlex
import time


class Index:
    """Keys kept in a sorted list and found by binary search (no dict)."""

    def __init__(self):
        self.keys, self.values = [], []

    def _find(self, key):
        lo, hi = 0, len(self.keys)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.keys[mid] < key:
                lo = mid + 1
            else:
                hi = mid
        return lo, lo < len(self.keys) and self.keys[lo] == key

    def get(self, key):
        i, found = self._find(key)
        return self.values[i] if found else None

    def put(self, key, value):
        """Insert or replace (last write wins). Returns True if the key is new."""
        i, found = self._find(key)
        if found:
            self.values[i] = value
        else:
            self.keys.insert(i, key)
            self.values.insert(i, value)
        return not found

    def delete(self, key):
        i, found = self._find(key)
        if found:
            del self.keys[i], self.values[i]
        return found

    def between(self, start, end):
        """Keys with start <= key <= end; an empty bound means no limit."""
        return [k for k in self.keys if (not start or k >= start) and (not end or k <= end)]


class Store:
    """Each entry is [value, expires_at]. Value is a str, a list, or an Index (hash)."""

    def __init__(self, path="data.db"):
        self.path = path
        self.index = Index()
        self.txn = None  # (snapshot, pending records) while a transaction is open
        if os.path.exists(path):  # replay the log to rebuild memory
            with open(path) as f:
                for line in f:
                    if line.strip():
                        self.apply(shlex.split(line))

    # --- writes: every change is a record that is applied, then logged ---
    def write(self, *record):
        result = self.apply(record)
        if self.txn:
            self.txn[1].append(record)  # held until COMMIT
        else:
            self._append([record])
        return result

    def _append(self, records):
        with open(self.path, "a") as f:
            f.write("".join(shlex.join(r) + "\n" for r in records))
            f.flush()
            os.fsync(f.fileno())

    def apply(self, record):
        """Change memory for one record. Used live and during replay."""
        op, args = record[0], record[1:]
        if op == "SET":
            self.index.put(args[0], [args[1], None])
        elif op == "DEL":
            return sum(1 for k in args if self.entry(k) and self.index.delete(k))
        elif op == "EXPIREAT":
            e = self.entry(args[0])
            if e:
                e[1] = float(args[1])
            return int(bool(e))
        elif op == "HSET":
            e = self.entry(args[0]) or self._new(args[0], Index())
            return int(e[0].put(args[1], args[2]))
        elif op in ("LPUSH", "RPUSH"):
            items = (self.entry(args[0]) or self._new(args[0], []))[0]
            items.insert(0 if op == "LPUSH" else len(items), args[1])
            return len(items)
        elif op == "LPOP":
            e = self.entry(args[0])
            return e[0].pop(0) if e and e[0] else None
        elif op in ("INCR", "DECR"):
            e = self.entry(args[0]) or self._new(args[0], "0")
            e[0] = str(int(e[0]) + (1 if op == "INCR" else -1))
            return int(e[0])
        elif op == "FLUSHDB":
            self.index = Index()

    def _new(self, key, value):
        entry = [value, None]
        self.index.put(key, entry)
        return entry

    # --- reads ---
    def entry(self, key):
        """Return a live entry, deleting it first if its TTL has passed."""
        e = self.index.get(key)
        if e and e[1] is not None and e[1] <= time.time():
            self.index.delete(key)
            return None
        return e

    def get(self, key):
        e = self.entry(key)
        return e[0] if e and isinstance(e[0], str) else None

    def ttl(self, key):
        e = self.entry(key)
        if not e:
            return -2
        return -1 if e[1] is None else math.ceil(e[1] - time.time())

    def range(self, start, end):
        return [k for k in self.index.between(start, end) if self.entry(k)]

    # --- transactions ---
    def begin(self):
        if self.txn:
            raise ValueError("transaction already open")
        self.txn = (copy.deepcopy(self.index), [])

    def commit(self):
        if not self.txn:
            raise ValueError("no transaction")
        self._append(self.txn[1])
        self.txn = None

    def abort(self):
        if not self.txn:
            raise ValueError("no transaction")
        self.index = self.txn[0]
        self.txn = None
