import unittest
from v5_state_ops import set_hunger, apply_rouse, damage, heal, earn_xp, spend_xp


def sample():
    return {"schema_version": 1, "ruleset": "V5", "chronicle_id": "test", "status": "active",
            "period": "2026", "country": "Fictional Republic", "city": "Example City",
            "public_log": [], "npc_registry": [], "factions": [],
            "character": {
                "character_id": "pc1", "name": "Test", "hunger": 2, "humanity": 7,
                "stains": 0, "blood_potency": 1,
                "attributes": {k: 2 for k in ("strength", "dexterity", "stamina", "charisma",
                  "manipulation", "composure", "intelligence", "wits", "resolve")},
                "skills": {}, "disciplines": {},
                "health": {"max": 5, "superficial": 0, "aggravated": 0},
                "willpower": {"max": 4, "superficial": 0, "aggravated": 0},
                "xp": {"earned": 0, "spent": 0, "available": 0}}}


class TestOps(unittest.TestCase):
    def test_hunger_immutable(self):
        old = sample()
        new, log = set_hunger(old, 3, "feeding failed")
        self.assertEqual(new["character"]["hunger"], 3)
        self.assertEqual(old["character"]["hunger"], 2)

    def test_rouse_stale(self):
        with self.assertRaises(ValueError):
            apply_rouse(sample(), {"hunger_before": 1, "hunger_after": 2, "die": 1})

    def test_damage_heal(self):
        s, _ = damage(sample(), "willpower", "superficial", 2)
        s, _ = heal(s, "willpower", "superficial", 1)
        self.assertEqual(s["character"]["willpower"]["superficial"], 1)

    def test_overflow_rejected(self):
        with self.assertRaises(ValueError):
            damage(sample(), "health", "aggravated", 6)

    def test_xp_accounting(self):
        s, _ = earn_xp(sample(), 5, "session")
        s, _ = spend_xp(s, 3, "trait", "V5 Core Rulebook")
        self.assertEqual(s["character"]["xp"], {"earned": 5, "spent": 3, "available": 2})

    def test_overspend(self):
        with self.assertRaises(ValueError):
            spend_xp(sample(), 1, "trait", "book")


if __name__ == "__main__":
    unittest.main()
