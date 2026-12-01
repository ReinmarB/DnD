"""Dice primitives for D&D 2024. All randomness uses Python random."""
import random
import re

_EXPRESSION = re.compile(r'([1-9][0-9]*)d([1-9][0-9]*)((?:[+-][0-9]+)*)')


def roll(dice_str: str, *, advantage: bool = False,
         disadvantage: bool = False, critical: bool = False) -> dict:
    """Roll NdS with signed integer modifiers. Advantage applies only to 1d20.

    Both advantage and disadvantage cancel. Critical doubles damage dice,
    not modifiers. Use attack_roll to determine whether an attack crits.
    'rolls' contains counted dice; 'all_rolls' includes discarded d20s.
    """
    match = _EXPRESSION.fullmatch(''.join(dice_str.lower().split()))
    if not match:
        raise ValueError('Expected NdS with optional signed integer modifiers')
    count, sides = map(int, match.group(1, 2))
    bonus = sum(map(int, re.findall(r'[+-][0-9]+', match.group(3))))
    if (advantage or disadvantage) and (count, sides) != (1, 20):
        raise ValueError('Advantage/disadvantage requires 1d20')
    if critical and (advantage or disadvantage):
        raise ValueError('Critical damage and d20 roll modes are separate')
    mode = 'normal' if advantage == disadvantage else ('advantage' if advantage else 'disadvantage')
    if mode != 'normal':
        all_rolls = [random.randint(1, 20) for _ in range(2)]
        rolls = [max(all_rolls) if advantage else min(all_rolls)]
    else:
        rolls = [random.randint(1, sides) for _ in range(count * (2 if critical else 1))]
        all_rolls = rolls.copy()
    return {'rolls': rolls, 'bonus': bonus, 'total': sum(rolls) + bonus,
            'all_rolls': all_rolls, 'mode': mode, 'critical_damage': critical}


def attack_roll(dice_str: str, ac: int, *, advantage: bool = False,
                disadvantage: bool = False) -> dict:
    """Resolve a standard attack against AC; special features are caller-owned."""
    match = _EXPRESSION.fullmatch(''.join(dice_str.lower().split()))
    if not match or tuple(map(int, match.group(1, 2))) != (1, 20):
        raise ValueError('Attack requires 1d20')
    result = roll(dice_str, advantage=advantage, disadvantage=disadvantage)
    natural = result['rolls'][0]
    result.update(natural=natural, ac=ac, critical_hit=natural == 20,
                  hit=natural == 20 or (natural != 1 and result['total'] >= ac))
    return result
