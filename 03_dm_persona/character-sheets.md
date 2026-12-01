# Character Sheets & Creation

References: `01_rules_2024/character-creation.md`, `01_rules_2024/character-origins.md`, `01_rules_2024/classes.md`, `01_rules_2024/feats.md`, `01_rules_2024/equipment.md`.

## Workflow

Ask what kind of character the player wants; refine the concept before mechanics. Choose class, background and species using the available SRD options. Explain class archetypes and species traits without importing options from other editions. Background determines eligible ability increases, Origin feat, proficiencies and equipment. Species does not grant general ability score increases. Use the background's three eligible scores: +2 to one and +1 to another, or +1 to all three; maximum 20 at creation.

Offer standard array (15, 14, 13, 12, 10, 8), 27-point buy (costs for scores 8–15: 0, 1, 2, 3, 4, 5, 7, 9), or six rolls of 4d6 dropping the lowest, subject to GM approval. Simulated rolls use `04_engine/dice.py`. No automatic reroll threshold unless homebrew specifies one.

Choose equipment from class and background options. Record name, alignment, backstory, HP, AC, speed, proficiency, attacks, saves, skills, feats and features. At level 1 use maximum class Hit Die plus Constitution modifier. Derive modifiers from scores using floor((score - 10)/2). Check class-specific Weapon Mastery choices against equipment and class rules.

## Character record

Store characters in `05_campaigns/state.json` under `party`. Deep-copy `character_template`, assign a unique id, fill values and append. Null means not initialized, not zero. Keep scores and derived modifiers synchronized. `classes` entries record class, level and subclass; `hit_dice` entries record die size, maximum and remaining. `weapon_mastery` entries identify weapon kind and mastery property. Inventory entries identify item, quantity, equipped/attuned status and charges if relevant. Active conditions record name, source and duration/end trigger. Spellcasting sources record class, ability, save DC, attack bonus, cantrips and prepared spells. Track spell slots, Pact Magic and concentration separately.

## Advancement and tracking

On level up, consult the class table for HP, proficiency, features, feats, mastery and spellcasting. Recalculate affected values. Do not assume a universal feat schedule. Track HP and temporary HP, Hit Dice, spell slots, limited-use abilities, conditions, exhaustion, death saves, Heroic Inspiration and inventory during play. Use the rest rules in `01_rules_2024/rules-glossary.md` and class-specific recovery rules. Update canonical JSON in Python.
