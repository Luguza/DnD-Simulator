"""Elven Lineage (XPHB 189)."""

from typing import ClassVar

from dndsim.features.base import Feature

__all__ = ["ElvenLineage"]


class ElvenLineage(Feature):
    """The spells of a lineage. A Wood Elf's Speed is the build's."""

    __slots__ = ()

    ID = "species.elf.elven_lineage"
    SOURCE_REF = (
        "XPHB 189",
        "You are part of a lineage that grants you supernatural abilities. Choose a "
        "lineage from the Elven Lineages table. You gain the level 1 benefit of that "
        "lineage. When you reach character levels 3 and 5, you learn a higher-level "
        "spell, as shown on the table. You always have that spell prepared. You can "
        "cast it once without a spell slot, and you regain the ability to cast it in "
        "that way when you finish a Long Rest. You can also cast the spell using any "
        "spell slots you have of the appropriate level. Intelligence, Wisdom, or "
        "Charisma is your spellcasting ability for the spells you cast with this trait "
        "(choose the ability when you select the lineage). Elven Lineages. Drow. Level "
        "1: The range of your Darkvision increases to 120 feet. You also know the "
        "Dancing Lights cantrip. Level 3: Faerie Fire. Level 5: Darkness. High Elf. "
        "Level 1: You know the Prestidigitation cantrip. Whenever you finish a Long "
        "Rest, you can replace that cantrip with a different cantrip from the Wizard "
        "spell list. Level 3: Detect Magic. Level 5: Misty Step. Wood Elf. Level 1: "
        "Your Speed increases to 35 feet. You also know the Druidcraft cantrip. Level "
        "3: Longstrider. Level 5: Pass without Trace.",
    )
    NEEDS_HOOK: ClassVar[tuple[str, ...]] = (
        "nothing casts: a Drow's Dancing Lights from character level 1, Faerie Fire "
        "from 3 and Darkness from 5 (#117)",
        "nothing casts: a High Elf's Prestidigitation, or another Wizard cantrip after "
        "a Long Rest, from character level 1, Detect Magic from 3 and Misty Step from "
        "5 (#117)",
        "nothing casts: a Wood Elf's Druidcraft from character level 1, Longstrider "
        "from 3 and Pass without Trace from 5 (#117)",
        "nothing casts: the ability chosen for these, and the one casting of each "
        "levelled spell without a slot that a Long Rest gives back (#117)",
        "no square is dark, and no sense is Darkvision: a Drow's 120 feet of it "
        "(#39 LIGHT)",
    )
    EXPECTATION = "Spells: nothing casts yet"
