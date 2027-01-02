"""M1's Fighter and the catalogue it loads against, shared by the runner's
contract tests and the M1 golden. The build is `builds/fighter_gwm_l5.yaml`."""

from pathlib import Path
from typing import Final

from dndsim.builds.loader import Catalogue, parse_build
from dndsim.builds.schema import BuildSpec
from origin_fixtures import (
    ALERT,
    FIGHTER,
    GREAT_WEAPON_FIGHTING,
    GREAT_WEAPON_MASTER,
    HUMAN,
    SAVAGE_ATTACKER,
    SOLDIER,
)
from weapon_fixtures import CHAIN_MAIL, GREATSWORD, HALBERD, LONGBOW, MAUL

BUILDS: Final = Path(__file__).parents[1] / "builds"

CATALOGUE: Final = Catalogue(
    classes={FIGHTER.name: FIGHTER},
    species={HUMAN.name: HUMAN},
    backgrounds={SOLDIER.name: SOLDIER},
    feats={
        f.name: f
        for f in (ALERT, GREAT_WEAPON_FIGHTING, GREAT_WEAPON_MASTER, SAVAGE_ATTACKER)
    },
    weapons={w.name: w for w in (GREATSWORD, HALBERD, LONGBOW, MAUL)},
    armour={CHAIN_MAIL.name: CHAIN_MAIL},
)


def fighter() -> BuildSpec:
    """M1's level 5 Fighter, as written in `builds/`."""
    return parse_build((BUILDS / "fighter_gwm_l5.yaml").read_text())
