"""Check the keyword split and the public reference without voice or model assets."""
import unittest

from vn_wake import kind, order, plan


class RealWakeTest(unittest.TestCase):
    def test_only_a_prefix_is_positive(self):
        for example, expected in [
                ("Trợ lý ơi, mở cửa", "call"), ("Đừng gọi trợ lý ơi", "embedded"),
                ("Trợ lý ới mở cửa", "rival"), ("Ai là trợ lý", "other"),
                ("Trợ lý mới", "rival"), ("Mở cửa", None)]:
            self.assertEqual(kind(example), expected)

    def test_split_keeps_reserved_recordings_out_of_development(self):
        rows = []
        for name, n, held in (("call", 112, 6), ("embedded", 42, 9),
                              ("rival", 50, 2), ("other", 108, 23)):
            rows.extend((f"synthetic-{name}-{i}", name, "test" if i < held else "train") for i in range(n))
        seen = set()
        for n, ids in plan(rows):
            self.assertEqual(len(ids), 78)
            self.assertFalse(seen.intersection(ids))
            seen.update(ids)
            self.assertEqual([rows[i][1] for i in ids], order(n))
            self.assertEqual(order(n).count("call"), 28)
            if n <= 2:
                self.assertTrue(all(rows[i][2] == "train" for i in ids))
        self.assertEqual(seen, set(range(312)))
