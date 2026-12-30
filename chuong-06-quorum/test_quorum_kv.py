import unittest
from itertools import combinations

from quorum_kv import (
    InvalidQuorumError,
    QuorumConfig,
    QuorumStore,
    QuorumUnavailableError,
    quorums_always_overlap,
)


class ValidatorTests(unittest.TestCase):
    def test_rules_match_brute_force_overlap(self):
        for n in range(1, 7):
            for nr in range(1, n + 1):
                for nw in range(1, n + 1):
                    with self.subTest(n=n, nr=nr, nw=nw):
                        config = QuorumConfig(n, nr, nw)
                        self.assertEqual(config.reads_see_writes, quorums_always_overlap(n, nr, nw))
                        self.assertEqual(config.writes_overlap, quorums_always_overlap(n, nw, nw))

    def test_exact_half_is_not_a_write_majority(self):
        self.assertFalse(QuorumConfig(4, 3, 2).valid)
        self.assertTrue(QuorumConfig(4, 2, 3).valid)

    def test_out_of_range_sizes(self):
        for args in [(0, 1, 1), (3, 0, 3), (3, 1, 4), (3, 4, 2)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                QuorumConfig(*args)

    def test_store_refuses_invalid_config(self):
        with self.assertRaises(InvalidQuorumError):
            QuorumStore(QuorumConfig(5, 2, 3))


class StoreTests(unittest.TestCase):
    def test_every_valid_config_reads_latest_write(self):
        for nr in range(1, 6):
            for nw in range(1, 6):
                config = QuorumConfig(5, nr, nw)
                if not config.valid:
                    continue
                with self.subTest(nr=nr, nw=nw):
                    store = QuorumStore(config)
                    for i in range(1, 4):
                        self.assertEqual(store.write("k", str(i)), i)
                        self.assertEqual(store.read("k"), (i, str(i)))

    def test_balanced_survives_every_pair_of_crashes(self):
        names = ["R1", "R2", "R3", "R4", "R5"]
        for before in combinations(names, 2):
            for after in combinations(names, 2):
                with self.subTest(before=before, after=after):
                    store = QuorumStore(QuorumConfig(5, 3, 3))
                    store.write("k", "old")
                    store.set_alive(before, False)
                    self.assertEqual(store.write("k", "new"), 2)
                    store.set_alive(before, True)
                    store.set_alive(after, False)
                    self.assertEqual(store.read("k"), (2, "new"))

    def test_rejected_write_changes_nothing(self):
        store = QuorumStore(QuorumConfig(3, 1, 3))
        store.write("k", "v")
        store.set_alive(["R2"], False)
        with self.assertRaises(QuorumUnavailableError):
            store.write("k", "lost")
        self.assertEqual({r.data["k"] for r in store.replicas}, {(1, "v")})

    def test_missing_key(self):
        self.assertEqual(QuorumStore(QuorumConfig(3, 2, 2)).read("none"), (0, None))


if __name__ == "__main__":
    unittest.main()
