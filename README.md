# CSCE 4350 Project 1 – Key-Value Store

Tobi (EUID: oaa0167)

A persistent key-value store in Python. Commands come in on STDIN, replies go
to STDOUT, and every write is appended to `data.db`, which is replayed on startup.

## Run

```bash
python3 main.py
```

Commands: `SET GET DEL EXISTS MSET MGET EXPIRE TTL RANGE BEGIN COMMIT ABORT
HSET HGET HGETALL LPUSH RPUSH LPOP LRANGE INCR DECR FLUSHDB EXIT`

## Test and lint

```bash
python3 -m unittest discover -s tests
ruff check . && ruff format --check .
```

## Files

- `kvstore.py` – sorted-array index (no dict) and append-only log
- `main.py` – command-line interface
- `tests/` – tests
- `gradebot_screenshot.png` – Gradebot results
