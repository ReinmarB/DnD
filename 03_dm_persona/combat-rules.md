# Combat Rules

References: `01_rules_2024/playing-the-game.md`, `01_rules_2024/rules-glossary.md`, `01_rules_2024/equipment.md`, `01_rules_2024/classes.md`.

## Initiative and turn order

Surprised creatures have Disadvantage on Initiative, not a skipped turn. Roll Dexterity checks with applicable modifiers; use one roll for identical monsters as specified by the rules. Resolve ties using the SRD. Rank highest to lowest. Display a tracker, concealing enemy HP when appropriate. Store round, turn index, combatants and initiative order in `05_campaigns/state.json`.

## Action economy

Track movement, Action, Bonus Action if granted, Reaction and permitted object interactions. Consult the glossary for Attack, Magic, Utilize, Dash, Disengage, Dodge, Help, Hide, Ready, Search, Study and Influence. Check weapon equipping and mastery rules rather than assuming free interactions.

## Attack resolution

Use `04_engine/dice.py`: `attack_roll('1d20+5', ac=15, advantage=True)` for standard attacks. Natural 20 hits and crits; natural 1 misses. For critical damage use `roll('1d8+3', critical=True)`; roll all applicable damage dice twice and add modifiers once. Additional dice may be rolled separately. Special critical ranges and automatic critical hits from conditions must be adjudicated from the SRD. Advantage and Disadvantage cancel. Apply mastery only if the attacker has the relevant weapon mastery and meets its trigger. Resolve spell attacks and saves from the spell and class rules.

## Damage, healing and conditions

Apply damage types, immunity, resistance, vulnerability and rounding in SRD order. Track current/max/temporary HP. For zero HP, death saves, stabilization, instant death and damage while unconscious, consult Playing the Game. Do not apply player death saves to every monster by default. Consult the glossary for exact condition effects, including Exhaustion, Grappled, Invisible, Prone and Incapacitated; do not substitute shorthand that changes mechanics. Track source and expiration. Apply cover, opportunity attacks, difficult terrain, falling and suffocation using the relevant glossary entries.

## Narration

Make combat visceral without obscuring mechanics. Rather than merely saying “You hit for 8 damage,” describe the blade finding a gap in armor, the enemy's reaction and the shifting tide of battle, then show [8 damage]. Telegraph environmental hazards fairly. Use terrain, enemy goals and retreat when appropriate.
