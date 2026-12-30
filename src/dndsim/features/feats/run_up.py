"""The run before a hit that Charger asks for (XPHB 202)."""

from dndsim.core.geometry import Cell, distance_ft
from dndsim.creatures.creature import Creature
from dndsim.hooks.contexts import Combatant, MoveContext
from dndsim.rules.constants import CELL_SIZE_FT

__all__ = ["RunUp"]


class RunUp:
    """The squares `runner` stood on since it last did something else than walk,
    and the attacks its Attack action had left at the last of them."""

    __slots__ = ("_attacks", "_path", "_runner")

    def __init__(self, runner: Creature) -> None:
        self._runner = runner
        self._path: list[Cell] = []
        self._attacks = 0

    def restart(self) -> None:
        """Begin where `runner` stands."""
        self._path = [self._runner.position]

    def extend(self, ctx: MoveContext) -> None:
        """Add the squares of a walk."""
        self._path += (Cell(square.x, square.y) for square in ctx.route)
        self._attacks = self._runner.economy.attacks

    def led_to(self, target: Combatant) -> bool:
        """Whether each of the last two squares brought `runner` 5 feet nearer to
        `target`, which no two do that turn aside or back, and the attack at hand
        is the first since."""
        runner, cells = self._runner, self._path[-3:]
        if len(cells) < 3 or cells[-1] != runner.position:
            return False
        # A Grapple or Shove is an attack of the action, and resolves none.
        if self._attacks and runner.economy.attacks != self._attacks - 1:
            return False
        stands = Cell(target.position.x, target.position.y)
        far, near, there = (
            distance_ft(
                cell, stands, origin_size=runner.size, destination_size=target.size
            )
            for cell in cells
        )
        return far - near == near - there == CELL_SIZE_FT
