import unittest

from room_samples import condition, metrics, unique


class PauseCorpusTest(unittest.TestCase):
    def test_paired_batches_match_source_counts_and_single_condition(self):
        self.assertEqual(condition("room-pause1"), ("pause", "original", 96))
        self.assertEqual(condition("room-pausenoise2"), ("pause", "noise10", 83))
        self.assertEqual(condition("room-rivals6-10db"), ("rivals", "music10", 53))
        self.assertEqual(condition("room-rivals6-0db"), ("rivals", "music0", 53))
        for name in ("room-pause3", "room-rivals7", "room-pausenoise1-0db", "room-pause1-5db"):
            with self.assertRaises(ValueError):
                condition(name)

    def test_collisions_and_unscored_requests_are_excluded(self):
        rows = [("a", 10), ("a", 10), ("b", 10), ("b", 4), ("c", 17), ("d", 11), ("e", 8)]
        self.assertEqual(unique(rows), {"a": 10, "c": 17})

    def test_even_an_accepted_pause_has_to_be_reported(self):
        exact = dict(words="2", durationMs="650", segments="1", asrUs="100", positive=True,
                     outcome="CONFIRM", errors="0")
        result = metrics([exact, dict(exact, outcome="ACCEPT"), dict(exact, errors="1"),
                          dict(exact, errors="2", asrUs="0", segments="0", outcome="REJECT")], True)
        self.assertEqual((result["decoded"], result["exact"], result["exactConfirm"]), (3, 2, 1))
        self.assertEqual((result["asks"], result["actions"], result["rejects"]), (2, 1, 1))
        with self.assertRaises(ValueError):
            metrics([exact], False)
        with self.assertRaises(ValueError):
            metrics([], True)
