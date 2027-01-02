"""The run before a hit that Charger asks for (XPHB 202)."""

from dndsim.core.geometry import Cell, distance_ft
from dndsim.creatures.creature import Creature
from dndsim.hooks.contexts import HitContext, MoveContext
from dndsim.rules.constants import CELL_SIZE_FT

__all__ = ["RunUp"]


class RunUp:
    """The squares `runner` stood on since it last did something else than walk."""

    __slots__ = ("_path", "_runner")

    def __init__(self, runner: Creature) -> None:
        self._runner = runner
        self._path: list[Cell] = []

    def restart(self) -> None:
        """Begin where `runner` stands."""
        self._path = [self._runner.position]

    def extend(self, ctx: MoveContext) -> None:
        """Add the squares of a walk."""
        self._path += (Cell(square.x, square.y) for square in ctx.route)

    def ended_in(self, ctx: HitContext) -> bool:
        """Whether the hit is a melee one of the Attack action on `runner`'s turn,
        and each of the last two squares brought `runner` 5 feet nearer to its
        target, which no two do that turn aside or back."""
        runner, target, attack = self._runner, ctx.defender, ctx.attack
        if attack.ranged or not (attack.attack_action and runner.on_own_turn):
            return False
        cells = self._path[-3:]
        if len(cells) < 3 or cells[-1] != runner.position:
            return False
        stands = Cell(target.position.x, target.position.y)
        far, near, there = (
            distance_ft(
                cell, stands, origin_size=runner.size, destination_size=target.size
            )
            for cell in cells
        )
        return far - near == near - there == CELL_SIZE_FT
