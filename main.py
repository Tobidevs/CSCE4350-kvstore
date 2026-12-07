"""CLI: read commands from STDIN, print replies to STDOUT. Missing values print ""."""

import shlex
import sys
import time

from kvstore import Store


def handle(store, cmd, args):
    """Run one command and return its reply lines."""
    if cmd == "SET":
        store.write("SET", args[0], args[1])
        return ["OK"]
    if cmd == "GET":
        return [store.get(args[0]) or ""]
    if cmd == "DEL":
        return [str(store.write("DEL", *args))]
    if cmd == "EXISTS":
        return ["1" if store.entry(args[0]) else "0"]
    if cmd == "MSET":
        for i in range(0, len(args), 2):
            store.write("SET", args[i], args[i + 1])
        return ["OK"]
    if cmd == "MGET":
        return [store.get(k) or "" for k in args]
    if cmd == "EXPIRE":
        return [str(store.write("EXPIREAT", args[0], str(time.time() + float(args[1]))))]
    if cmd == "TTL":
        return [str(store.ttl(args[0]))]
    if cmd == "RANGE":
        return [*store.range(args[0], args[1]), "END"]
    if cmd in ("BEGIN", "COMMIT", "ABORT"):
        getattr(store, cmd.lower())()
        return ["OK"]
    if cmd == "HSET":
        return [str(store.write("HSET", args[0], args[1], args[2]))]
    if cmd == "HGET":
        e = store.entry(args[0])
        return [(e[0].get(args[1]) if e else None) or ""]
    if cmd == "HGETALL":
        e = store.entry(args[0])
        return [x for pair in (zip(e[0].keys, e[0].values) if e else []) for x in pair]
    if cmd in ("LPUSH", "RPUSH", "INCR", "DECR"):
        return [str(store.write(cmd, *args))]
    if cmd == "LPOP":
        return [store.write("LPOP", args[0]) or ""]
    if cmd == "LRANGE":
        e = store.entry(args[0])
        items = e[0] if e else []
        stop = int(args[2])
        return items[int(args[1]) : (stop + 1) or None]
    if cmd == "FLUSHDB":
        store.write("FLUSHDB")
        return ["OK"]
    return [f"ERR unknown command {cmd}"]


def main():
    store = Store()
    for line in iter(sys.stdin.readline, ""):
        tokens = shlex.split(line)
        if not tokens:
            continue
        cmd, args = tokens[0].upper(), tokens[1:]
        if cmd == "EXIT":
            break
        try:
            lines = handle(store, cmd, args)
        except IndexError:
            lines = ["ERR wrong number of arguments"]
        except Exception as exc:  # bad input should never crash the program
            lines = [f"ERR {exc}"]
        print("\n".join(lines) if lines else "", flush=True)


if __name__ == "__main__":
    main()
