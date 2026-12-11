"""Atomic in-memory V5 resource changes. Caller must persist to GitHub.

Pure operations work on deep copies; no mutation if validation fails.
Damage classification and healing costs are adjudicated by V5 rules externally.
"""
from copy import deepcopy
from v5_state import validate, check_int


def _change(state, operation):
    draft = deepcopy(validate(state))
    if draft["character"] is None:
        raise ValueError("No character")
    result = operation(draft["character"])
    validate(draft)
    return draft, result


def set_hunger(state, value, reason):
    check_int(value, "hunger", 0, 5)
    if not reason:
        raise ValueError("Reason required")
    def update(c):
        old = c["hunger"]
        c["hunger"] = value
        return {"old": old, "new": value, "reason": reason}
    return _change(state, update)


def apply_rouse(state, rouse_result):
    """Apply a genuine result from v5_dice.rouse, not a narrated outcome."""
    def update(c):
        if c["hunger"] != rouse_result["hunger_before"]:
            raise ValueError("Stale Rouse result")
        c["hunger"] = rouse_result["hunger_after"]
        return {"hunger": c["hunger"], "die": rouse_result["die"]}
    return _change(state, update)


def damage(state, track, kind, amount):
    if track not in ("health", "willpower") or kind not in ("superficial", "aggravated"):
        raise ValueError("Unknown damage track or kind")
    check_int(amount, "amount", 0)
    def update(c):
        t = c[track]
        if t["superficial"] + t["aggravated"] + amount > t["max"]:
            raise ValueError("Damage exceeds track; resolve impairment/overflow per V5 rules first")
        t[kind] += amount
        return {"track": track, "kind": kind, "amount": amount}
    return _change(state, update)


def heal(state, track, kind, amount):
    if track not in ("health", "willpower") or kind not in ("superficial", "aggravated"):
        raise ValueError("Unknown damage track or kind")
    check_int(amount, "amount", 0)
    def update(c):
        t = c[track]
        if amount > t[kind]:
            raise ValueError("Cannot heal more than recorded damage")
        t[kind] -= amount
        return {"track": track, "kind": kind, "amount": amount}
    return _change(state, update)


def earn_xp(state, amount, reason):
    check_int(amount, "amount", 1)
    if not reason:
        raise ValueError("XP reason required")
    def update(c):
        c["xp"]["earned"] += amount
        c["xp"]["available"] += amount
        c.setdefault("xp_log", []).append({"type": "earn", "amount": amount, "reason": reason})
        return c["xp"]["available"]
    return _change(state, update)


def spend_xp(state, amount, trait, source_rule):
    check_int(amount, "amount", 1)
    if not trait or not source_rule:
        raise ValueError("Trait and rules citation required")
    def update(c):
        if amount > c["xp"]["available"]:
            raise ValueError("Insufficient XP")
        c["xp"]["spent"] += amount
        c["xp"]["available"] -= amount
        c.setdefault("xp_log", []).append({"type": "spend", "amount": amount, "trait": trait,
                                           "source_rule": source_rule})
        return c["xp"]["available"]
    return _change(state, update)
