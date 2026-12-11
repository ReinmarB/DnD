"""Vampire: The Masquerade V5 dice. Independent of D&D engine.

Randomness: secrets.randbelow; rng injectable for deterministic testing.
This module returns mechanical results, not narrated Beast consequences.
"""
import secrets


def d10(rng=None):
    """rng, when supplied, must accept n=10 and return an integer in [0, 9]."""
    value = (rng or secrets.randbelow)(10)
    if type(value) is not int or not 0 <= value < 10:
        raise ValueError("rng must return integer 0..9")
    return value + 1


def resolve(normal, hunger, difficulty=1):
    """Resolve already rolled dice. A pair of tens adds two bonus successes."""
    if type(difficulty) is not int or difficulty < 0:
        raise ValueError("difficulty must be a nonnegative integer")
    for group in (normal, hunger):
        if not isinstance(group, (list, tuple)) or any(type(x) is not int or x < 1 or x > 10 for x in group):
            raise ValueError("dice must be d10 values")
    all_dice = list(normal) + list(hunger)
    tens = all_dice.count(10)
    pairs = tens // 2
    successes = sum(x >= 6 for x in all_dice) + 2 * pairs
    success = successes >= difficulty
    return {
        "normal": list(normal), "hunger": list(hunger),
        "difficulty": difficulty, "base_successes": sum(x >= 6 for x in all_dice),
        "critical_pairs": pairs, "successes": successes, "success": success,
        "messy_critical": success and pairs > 0 and 10 in hunger,
        "bestial_failure": not success and 1 in hunger,
        "margin": successes - difficulty,
    }


def pool(dice_count, hunger_level, difficulty=1, rng=None):
    if type(dice_count) is not int or not 0 <= dice_count <= 100:
        raise ValueError("dice_count must be 0..100")
    if type(hunger_level) is not int or not 0 <= hunger_level <= 5:
        raise ValueError("hunger_level must be 0..5")
    hunger_count = min(dice_count, hunger_level)
    normal_count = dice_count - hunger_count
    return resolve([d10(rng) for _ in range(normal_count)],
                   [d10(rng) for _ in range(hunger_count)], difficulty)


def willpower_reroll(previous, indices, rng=None):
    """Spend 1 superficial Willpower externally; reroll <=3 NORMAL dice once.
    indices are zero-based positions in the normal dice only.
    """
    if not isinstance(indices, (list, tuple)) or not 1 <= len(indices) <= 3:
        raise ValueError("select one to three normal dice")
    if len(set(indices)) != len(indices) or any(type(i) is not int or i < 0 or i >= len(previous["normal"]) for i in indices):
        raise ValueError("invalid or duplicate normal die index")
    normal = list(previous["normal"])
    before = [normal[i] for i in indices]
    for i in indices:
        normal[i] = d10(rng)
    result = resolve(normal, previous["hunger"], previous["difficulty"])
    result.update(willpower_reroll={"indices": list(indices), "before": before,
                                    "after": [normal[i] for i in indices],
                                    "superficial_willpower_cost": 1})
    return result


def rouse(hunger_level, rng=None):
    if type(hunger_level) is not int or not 0 <= hunger_level <= 5:
        raise ValueError("hunger_level must be 0..5")
    die = d10(rng)
    return {"die": die, "rouse_success": die >= 6,
            "hunger_before": hunger_level,
            "hunger_after": hunger_level if die >= 6 else min(5, hunger_level + 1),
            "at_max_hunger": hunger_level == 5}


if __name__ == "__main__":
    print(pool(6, 2, 3))
