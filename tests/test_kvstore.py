import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kvstore import Index, Store  # noqa: E402


def run(cwd, *commands):
    """Pipe commands into main.py and return its output lines."""
    out = subprocess.run(
        [sys.executable, os.path.join(ROOT, "main.py")],
        input="\n".join(commands) + "\n",
        capture_output=True,
        text=True,
        cwd=cwd,
        check=True,
    )
    return out.stdout.splitlines()


class KVStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_index_sorted_and_last_write_wins(self):
        index = Index()
        for key in ["c", "a", "b", "a"]:
            index.put(key, key)
        self.assertEqual(index.keys, ["a", "b", "c"])

    def test_set_get_overwrite_missing(self):
        out = run(self.dir, "SET k 1", "SET k 2", "GET k", "GET nope")
        self.assertEqual(out, ["OK", "OK", "2", ""])
        self.assertTrue(os.path.exists(os.path.join(self.dir, "data.db")))

    def test_persistence_after_restart(self):
        run(self.dir, "SET k v", "HSET h f x", "RPUSH l a", "INCR n")
        self.assertEqual(
            run(self.dir, "GET k", "HGET h f", "LRANGE l 0 -1", "GET n"), ["v", "x", "a", "1"]
        )

    def test_commands(self):
        out = run(
            self.dir,
            "MSET a 1 b 2 c 3",
            "MGET b a z",
            "DEL a",
            "EXISTS a",
            "RANGE b c",
            'RANGE "" b',
            "LPUSH l x",
            "RPUSH l y",
            "LPOP l",
            "DECR n",
        )
        self.assertEqual(
            out, ["OK", "2", "1", "", "1", "0", "b", "c", "END", "b", "END", "1", "2", "x", "-1"]
        )

    def test_transactions(self):
        out = run(
            self.dir, "BEGIN", "SET t 1", "GET t", "ABORT", "GET t", "BEGIN", "SET t 2", "COMMIT"
        )
        self.assertEqual(out, ["OK", "OK", "1", "OK", "", "OK", "OK", "OK"])
        self.assertEqual(run(self.dir, "GET t"), ["2"])

    def test_ttl(self):
        store = Store(os.path.join(self.dir, "data.db"))
        store.write("SET", "k", "v")
        self.assertEqual(store.ttl("k"), -1)
        store.write("EXPIREAT", "k", "0")  # already in the past
        self.assertIsNone(store.get("k"))
        self.assertEqual(store.ttl("k"), -2)


if __name__ == "__main__":
    unittest.main()
