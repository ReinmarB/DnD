"""Run: python -m unittest discover -s 06_vampire_v5/engine -p 'test_*.py'"""
import unittest
from v5_dice import pool, resolve, willpower_reroll, rouse
from v5_state import validate


class TestDice(unittest.TestCase):
    def test_pair_of_tens_four_successes(self):
        r = resolve([10, 10], [], 4)
        self.assertEqual(r["successes"], 4)
        self.assertTrue(r["success"])
        self.assertFalse(r["messy_critical"])

    def test_messy_critical(self):
        r = resolve([10], [10], 4)
        self.assertTrue(r["messy_critical"])

    def test_bestial_failure(self):
        r = resolve([2], [1], 1)
        self.assertTrue(r["bestial_failure"])

    def test_success_not_bestial(self):
        r = resolve([6], [1], 1)
        self.assertFalse(r["bestial_failure"])

    def test_hunger_replaces_dice(self):
        r = pool(2, 5, 1, rng=lambda n: 9)
        self.assertEqual(r["normal"], [])
        self.assertEqual(r["hunger"], [10, 10])

    def test_willpower_only_normal(self):
        p = resolve([1, 2, 3], [1], 2)
        r = willpower_reroll(p, [0, 1], rng=lambda n: 9)
        self.assertEqual(r["hunger"], [1])
        self.assertEqual(r["normal"], [10, 10, 3])
        self.assertEqual(r["willpower_reroll"]["superficial_willpower_cost"], 1)
        with self.assertRaises(ValueError):
            willpower_reroll(p, [3], rng=lambda n: 9)

    def test_rouse(self):
        self.assertEqual(rouse(2, rng=lambda n: 0)["hunger_after"], 3)
        self.assertEqual(rouse(2, rng=lambda n: 9)["hunger_after"], 2)
        self.assertEqual(rouse(5, rng=lambda n: 0)["hunger_after"], 5)

    def test_active_requires_historical_coordinates(self):
        base = {"schema_version": 1, "ruleset": "V5", "chronicle_id": "test",
                "status": "active", "character": {
                    "character_id": "pc1", "name": "Test",
                    "attributes": {k: 2 for k in ("strength", "dexterity", "stamina",
                        "charisma", "manipulation", "composure", "intelligence", "wits", "resolve")},
                    "skills": {}, "disciplines": {}, "hunger": 1, "humanity": 7,
                    "stains": 0, "blood_potency": 1,
                    "health": {"max": 5, "superficial": 0, "aggravated": 0},
                    "willpower": {"max": 4, "superficial": 0, "aggravated": 0},
                    "xp": {"earned": 0, "spent": 0, "available": 0}},
                "public_log": [], "npc_registry": [], "factions": []}
        with self.assertRaisesRegex(ValueError, "period"):
            validate(base)
        base.update(period="1890", country="United Kingdom", city="London")
        self.assertIs(validate(base), base)

    def test_tracker_pool_without_hunger(self):
        r = pool(4, 0, 2, rng=lambda n: 9)
        self.assertEqual(len(r["hunger"]), 0)
        self.assertEqual(len(r["normal"]), 4)

    def test_validation_initial(self):
        state = {"schema_version": 1, "ruleset": "V5", "chronicle_id": "test",
                 "status": "awaiting_character_creation", "character": None,
                 "public_log": [], "npc_registry": [], "factions": []}
        self.assertIs(validate(state), state)


if __name__ == "__main__":
    unittest.main()
