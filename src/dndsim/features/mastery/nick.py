"""Nick, a weapon mastery property (XPHB 214)."""

from collections.abc import Sequence
from typing import Any, ClassVar

from dndsim.actions.attack import LightAttack
from dndsim.actions.base import Action
from dndsim.core.log import EventLog
from dndsim.core.rng import Rng
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import Weapon
from dndsim.engine.attack import PREVENTED, AttackResult
from dndsim.engine.query import enemies_of
from dndsim.engine.world import World
from dndsim.features.base import Feature
from dndsim.rules.enums import ActionCost, Mastery

__all__ = ["Nick", "NickAttack"]


class NickAttack(LightAttack):
    """The Light property's extra attack, made with a weapon whose Nick `actor`
    can use, as part of the Attack action."""

    __slots__ = ()

    ID: ClassVar[str] = "mastery.nick"
    COST: ClassVar[ActionCost | None] = None

    def __init__(
        self,
        actor: Creature,
        target: Creature,
        *,
        weapon: Weapon,
        log: EventLog | None = None,
        world: World | None = None,
    ) -> None:
        super().__init__(actor, target, weapon=weapon, log=log, world=world)
        self.attack_action = True

    def _permits(self) -> bool:
        weapon = self.weapon
        return (
            weapon is not None
            and weapon.mastery is Mastery.NICK
            and weapon.name in self.actor.stats.mastered_weapons
            and super()._permits()
        )

    def _perform(self, rng: Rng) -> AttackResult:
        result = super()._perform(rng)
        if result is PREVENTED:
            # It has no cost to have lost, and would be offered for ever.
            self.actor.economy.light_attack_made = True
        return result


class Nick(Feature):
    """Offers `NickAttack` once the Attack action has earned the extra attack."""

    __slots__ = ()

    ID = "mastery.nick"
    COMMANDS: ClassVar[tuple[str, ...]] = (NickAttack.ID,)
    SOURCE_REF = (
        "XPHB 214",
        "When you make the extra attack of the Light property, you can make it as "
        "part of the Attack action instead of as a Bonus Action. You can make this "
        "extra attack only once per turn.",
    )
    # No profile: the extra attack is the Light property's, and no key says that
    # the Bonus Action is kept.
    EXPECTATION = "The extra attack takes a second weapon: a trial's owner has one"

    def commands(self, world: World) -> Sequence[Action[Any]]:
        """One for each enemy and each weapon held or carried with Nick."""
        actor = self.creature
        if actor.economy.light_attack is None:
            return ()
        arms = dict.fromkeys((*actor.held, *actor.stowed))
        return [
            NickAttack(actor, enemy, weapon=weapon, log=world.log, world=world)
            for enemy in enemies_of(world, actor)
            for weapon in arms
            if weapon.mastery is Mastery.NICK
        ]
