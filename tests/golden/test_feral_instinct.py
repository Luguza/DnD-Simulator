"""Feral Instinct (XPHB 53): "Your instincts are so honed that you have Advantage on
Initiative rolls."

The Barbarian has Dexterity 14: +2. The last face of each script is the tiebreak.
"""

from dndsim.creatures.creature import Creature
from dndsim.engine.turn import roll_initiative
from dndsim.features.classes.barbarian.feral_instinct import FeralInstinct
from golden_harness import ScriptedRngFactory
from interaction_fixtures import creature


def barbarian(*, has: bool = True) -> Creature:
    owner = creature("Barbarian", dexterity=14)
    if has:
        owner.attach(FeralInstinct(owner))
    return owner


def test_initiative_has_advantage(scripted_rng: ScriptedRngFactory) -> None:
    # The higher of 4 and 15: 15 + 2 = 17.
    rng = scripted_rng([4, 15, 1])
    assert roll_initiative(barbarian(), rng=rng).initiative == 17
    assert rng.exhausted


def test_surprised_it_rolls_one_d20(scripted_rng: ScriptedRngFactory) -> None:
    # Advantage and Disadvantage cancel: 4 + 2 = 6.
    rng = scripted_rng([4, 1])
    assert roll_initiative(barbarian(), rng=rng, surprised=True).initiative == 6


def test_without_it_one_d20(scripted_rng: ScriptedRngFactory) -> None:
    # 4 + 2 = 6.
    rng = scripted_rng([4, 1])
    assert roll_initiative(barbarian(has=False), rng=rng).initiative == 6
