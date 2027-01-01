"""`HealingTouch`, a use of Hand of Healing: whom it is for and what it does
(XPHB 104)."""

from collections.abc import Mapping
from typing import Any

from dndsim.core.dice import Dice
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.engine.healing import heal
from dndsim.engine.query import allies_of
from dndsim.engine.world import World
from dndsim.features.classes.monk.mercy.physicians_touch import CURED, has_touch
from dndsim.rules.enums import Ability, Condition

__all__ = ["HealingTouch"]


class HealingTouch:
    """What `creature` does with its hand in `world`, for `dice` and its Wisdom
    modifier."""

    __slots__ = ("creature", "dice", "world")

    def __init__(self, creature: Creature, world: World, dice: Dice) -> None:
        self.creature = creature
        self.world = world
        self.dice = dice

    def _ailments(self, one: Creature) -> list[Condition]:
        """The conditions of `one` that the owner could end."""
        if not has_touch(self.creature):
            return []
        return [each for each in CURED.values() if one.has_condition(each)]

    def patients(self) -> list[Creature]:
        """The owner and the allies within its touch that it would do some good."""
        me = self.creature
        return [
            one
            for one in (me, *allies_of(self.world, me))
            if me.distance_to(one) <= 5 and (one.hp < one.max_hp or self._ailments(one))
        ]

    def chosen(self, choices: Mapping[str, Any]) -> Creature | None:
        """The first of `patients()` in the order that `choices` put them in."""
        me, own, found = self.creature, choices["own"], self.patients()
        order = list(choices["patient"])
        if own != "never":
            order.insert(0 if own == "first" else len(order), me)
        if choices["down"]:
            order[:0] = [one for one in found if one.is_down]
        return next((one for one in order if one in found), None)

    def heal(self, one: Creature, choices: Mapping[str, Any], rng: Rng) -> None:
        """Heals `one`, and ends the condition chosen, or else another it has."""
        me = self.creature
        wisdom = me.modifier(Ability.WISDOM)
        heal(one, rng=rng, dice=self.dice, flat=wisdom, healer=me)
        held = self._ailments(one)
        first = CURED[choices["cure"]]
        ended = held if first not in held else [first]
        for effect in tuple(one.effects):
            if ended and ended[0] in effect.CONDITIONS:
                one.effects.remove(effect)
