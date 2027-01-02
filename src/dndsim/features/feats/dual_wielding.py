"""The extra attack of Dual Wielder's Enhanced Dual Wielding (XPHB 203)."""

from typing import ClassVar

from dndsim.actions.attack import LightAttack
from dndsim.core.rng import Rng
from dndsim.creatures.stats import UNARMED_STRIKE
from dndsim.engine.attack import AttackResult
from dndsim.rules.enums import WeaponProperty

__all__ = ["DualWieldingAttack"]


class DualWieldingAttack(LightAttack):
    """A Bonus Action attack with a Melee weapon that is not Two-Handed, other
    than the Light weapon the Attack action attacked with. It is made beside the
    Light property's own extra attack, not instead of it."""

    __slots__ = ()

    ID: ClassVar[str] = "feat.dual_wielder"

    def _permits(self) -> bool:
        weapon = self.weapon
        return (
            weapon is not None
            and weapon != UNARMED_STRIKE
            and not weapon.ranged
            and not weapon.has(WeaponProperty.TWO_HANDED)
            and self.actor.economy.light_attack is not None
            and super(LightAttack, self)._permits()
            and self._draws_another(weapon)
        )

    def _perform(self, rng: Rng) -> AttackResult:
        economy = self.actor.economy
        made = economy.light_attack_made
        result = super()._perform(rng)
        economy.light_attack_made = made
        return result
