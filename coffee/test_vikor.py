import json
import unittest

from .vikor import CRITERIA, rank


def cafe(name, price=300, walk=1, wait=1, coffee=5):
    return dict(name=name, price=price, walk=walk, wait=wait, coffee=coffee,
                lavender=4, texture=4, seating=4, quiet=4)


def weights(**values):
    return {c.key: values.get(c.key, 0) for c in CRITERIA}


def selected(result):
    return [row["name"] for row in result["rows"] if row["selected"]]


class VikorTests(unittest.TestCase):
    def test_price_and_taste_by_hand(self):
        cafes = [cafe("A", 200), cafe("B", 240, coffee=4, wait=9), cafe("C", 280, coffee=1)]
        w = weights(price=2, coffee=1)
        result = rank(cafes, w)
        row = result["rows"][1]
        # У B потери по цене и вкусу равны 1/3 и 1/12. Максимум R в группе равен 2/3.
        self.assertEqual((row["s"], row["r"], row["q"]), (5/12, 1/3, 29/64))
        price, _, wait, coffee = row["contributions"][:4]
        self.assertEqual((price["best"], price["worst"], price["weight"]), (200, 280, 2/3))
        self.assertEqual((coffee["best"], coffee["worst"], coffee["gap"]), (5, 1, 1/4))
        self.assertEqual((wait["gap"], wait["loss"]), (1, 0))
        self.assertTrue(price["is_max"])
        self.assertFalse(coffee["is_max"])
        self.assertEqual(selected(result), ["A", "B"])
        self.assertEqual(rank(cafes, w, "1")["rows"][1]["q"], 5/12)
        self.assertEqual(rank(cafes, w, "0")["rows"][1]["q"], 1/2)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertNotIn("s", cafes[1])

    def test_advantage_at_exact_threshold(self):
        cafes = [cafe(name, price) for name, price in zip("DCBA", (360, 340, 320, 300))]
        result = rank(cafes, weights(price=1))
        self.assertEqual((result["delta"], result["dq"]), (1/3, 1/3))
        self.assertTrue(result["c1"] and result["c2"])
        self.assertEqual(selected(result), ["A"])

    def test_closeness_excludes_boundary(self):
        cafes = [cafe(name, price) for name, price in zip("ABCD", (300, 310, 320, 360))]
        result = rank(cafes, weights(price=1))
        self.assertFalse(result["c1"])
        self.assertEqual(selected(result), ["A", "B"])

    def test_constant_r_and_unrounded_advantage(self):
        cafes = [cafe("A", 320), cafe("B", 300, 2, 2), cafe("C", 320, 2)]
        w = weights(price=1, walk=1, wait=1)
        # R = 1/3 у всех, Q у B и C равен v. Порог равен 1/2.
        self.assertTrue(rank(cafes, w, "0.5")["c1"])
        result = rank(cafes, w, "0.49999999999999999999")
        self.assertFalse(result["c1"])
        self.assertEqual(selected(result), ["A", "B", "C"])
        details = result["rows"][1]["contributions"]
        self.assertEqual([d["key"] for d in details if d["is_max"]], ["walk", "wait"])

    def test_only_stability_fails(self):
        cafes = [cafe("A", 320), cafe("B", 314, 15, 15), cafe("C", 315, 7), cafe("D", 300, 21, 21)]
        w = weights(price=1, walk=1, wait=1)
        result = rank(cafes, w, "0.55")
        self.assertTrue(result["c1"])
        self.assertFalse(result["c2"])
        self.assertEqual([r["q"] for r in result["rows"]], [0.1, 0.45, 0.55, 0.95])
        self.assertEqual(selected(result), ["C", "A"])
        # При v = 0,5 второе место делят A и B.
        self.assertEqual(selected(rank(cafes, w, "0.5")), ["C", "A", "B"])

    def test_tied_leaders(self):
        cafes = [cafe("C", 314, 9), cafe("B", 310, 11, 11), cafe("A", 320), cafe("D", 300, 21, 21)]
        result = rank(cafes, weights(price=1, walk=1, wait=1), "0.5")
        self.assertTrue(result["c2"])
        self.assertEqual([r["rank_q"] for r in result["rows"]], [1, 1, 3, 4])
        self.assertEqual(result["rows"][0]["name"], "B")
        self.assertEqual(result["rows"][0]["rank_r"], 1)

    def test_identical_cafes(self):
        result = rank([cafe("A"), cafe("B")], weights(lavender=5))
        self.assertFalse(result["c1"])
        self.assertTrue(result["c2"])
        self.assertEqual(selected(result), ["A", "B"])
        for row in result["rows"]:
            self.assertEqual((row["s"], row["r"], row["q"]), (0, 0, 0))
            self.assertEqual((row["rank_s"], row["rank_r"], row["rank_q"]), (1, 1, 1))
            self.assertFalse(any(c["is_max"] for c in row["contributions"]))

    def test_invalid_inputs(self):
        cafes = [cafe("A"), cafe("B")]
        for price in (-1, 0, 6, 1.5):
            with self.subTest(price=price), self.assertRaises(ValueError):
                rank(cafes, weights(price=price))
        with self.assertRaises(ValueError):
            rank(cafes, weights(price=1), "1.01")
        with self.assertRaises(ValueError):
            rank(cafes[:1], weights(price=1))
