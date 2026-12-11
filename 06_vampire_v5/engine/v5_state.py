"""V5 JSON validation and atomic LOCAL storage. No automatic GitHub sync."""
import json
import os
import tempfile
from pathlib import Path


def check_int(value, name, lo=0, hi=None):
    if type(value) is not int or value < lo or (hi is not None and value > hi):
        raise ValueError(f"{name} must be integer in {lo}..{hi}")
    return value


def validate(state):
    if not isinstance(state, dict) or state.get("schema_version") != 1 or state.get("ruleset") != "V5":
        raise ValueError("Expected V5 schema v1")
    if not isinstance(state.get("chronicle_id"), str) or not state["chronicle_id"]:
        raise ValueError("Missing chronicle ID")
    if state.get("status") not in ("awaiting_character_creation", "active", "paused", "completed"):
        raise ValueError("Invalid status")
    if state.get("status") == "active":
        for field in ("period", "country", "city"):
            if not isinstance(state.get(field), str) or not state[field].strip():
                raise ValueError(f"Active chronicle requires {field}")
    if not isinstance(state.get("public_log"), list) or not isinstance(state.get("npc_registry"), list):
        raise ValueError("Invalid logs")
    if not isinstance(state.get("factions"), list):
        raise ValueError("Invalid factions")
    c = state.get("character")
    if c is None:
        if state["status"] == "active":
            raise ValueError("Active chronicle requires a character")
    else:
        if not isinstance(c, dict) or not c.get("name") or not c.get("character_id"):
            raise ValueError("Incomplete identity")
        attrs = c.get("attributes", {})
        expected = {"strength", "dexterity", "stamina", "charisma", "manipulation", "composure",
                    "intelligence", "wits", "resolve"}
        if set(attrs) != expected:
            raise ValueError("Nine attributes required")
        for key, value in attrs.items():
            check_int(value, key, 1, 5)
        for key in ("hunger", "humanity", "stains", "blood_potency"):
            check_int(c[key], key, 0, {"hunger": 5, "humanity": 10, "stains": 10, "blood_potency": 10}[key])
        for track in ("health", "willpower"):
            t = c[track]
            mx = check_int(t["max"], track + ".max", 1)
            sup = check_int(t["superficial"], track + ".superficial")
            agg = check_int(t["aggravated"], track + ".aggravated")
            if sup + agg > mx:
                raise ValueError("Damage exceeds track")
        if not isinstance(c.get("skills"), dict) or not isinstance(c.get("disciplines"), dict):
            raise ValueError("Missing skills or disciplines")
        for k, v in c["skills"].items():
            check_int(v, "skill " + k, 0, 5)
        for k, v in c["disciplines"].items():
            if not isinstance(v, dict):
                raise ValueError("Discipline entry must include level and powers")
            check_int(v["level"], "discipline level", 1, 5)
            if not isinstance(v.get("powers"), list):
                raise ValueError("Missing selected powers")
        xp = c.get("xp", {})
        for key in ("earned", "spent", "available"):
            check_int(xp[key], "xp." + key)
        if xp["earned"] - xp["spent"] != xp["available"]:
            raise ValueError("XP accounting mismatch")
    json.dumps(state, ensure_ascii=False, allow_nan=False)
    return state


def save_local(state, path):
    validate(state)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".v5-", suffix=".json", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return path


def load_local(path):
    with open(path, encoding="utf-8") as handle:
        return validate(json.load(handle))
