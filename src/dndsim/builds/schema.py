"""The shape of a build file and a party file, as written.

Shape only: every name here is checked against the imported content by
`builds/loader.py`. `docs/decisions.md` § w2f, § w4m.
"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

__all__ = ["BuildSpec", "Equipment", "FeatChoice", "PartySpec"]


class _Spec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Equipment(_Spec):
    """What the character wields, carries, wears and carries on its arm; each
    named as the XPHB tables print it. `weapon` is held in the main hand,
    `two_handed` in two hands when it is Versatile, and `off_hand` in the
    other. `carried` counts what is carried beside: weapons, and pieces of
    ammunition (an `Arrow`, not `Arrows (20)`)."""

    weapon: str | None = None
    two_handed: bool = False
    off_hand: str | None = None
    carried: dict[str, int] = {}
    armour: str | None = None
    shield: bool = False


class FeatChoice(_Spec):
    """The feat taken at one Ability Score Improvement level. `increases` is
    the choice of a feat that offers one, by ability name, `weapon_mastery` the
    weapon the Weapon Master feat masters, `skills` the skills chosen for it, and
    `expertise` the one it gives Expertise in."""

    level: int
    feat: str
    increases: dict[str, int] | None = None
    weapon_mastery: str | None = None
    skills: list[str] = []
    expertise: str | None = None


class BuildSpec(_Spec):
    """One single-classed character, levels 1-12.

    `lineage` is the option a species offers, as the XPHB prints it: a dragon,
    a giant, an Elf's or a Gnome's lineage, a legacy. `species_skill` is the
    skill it lets its member choose, and `origin_feat` the feat, with the
    skills chosen for it in `origin_feat_skills`; `background_feat_skills` are those
    of the background's feat.
    `abilities` are the scores before the background's increases, by
    ability name. `skills` are the class's choices; the background's are its
    own, `subclass_skills` are those a subclass offers, and `extra_skill` is the
    one a Barbarian's Primal Knowledge does. `expertise` are the skills its class
    gives Expertise in, in the order its levels do. `additional_fighting_style`
    is the one a subclass grants beside the class's, and `maneuvers` those a Battle
    Master knows. `features` are the ids of the features the character has,
    attached in the order written. `apl` is the action priority list's rows,
    `None` for the default policy.
    """

    name: str
    class_: str = Field(alias="class")
    level: int
    subclass: str | None = None
    species: str
    size: str | None = None
    lineage: str | None = None
    species_skill: str | None = None
    origin_feat: str | None = None
    origin_feat_skills: list[str] = []
    background: str
    background_feat_skills: list[str] = []
    abilities: dict[str, int]
    background_increases: dict[str, int]
    skills: list[str]
    subclass_skills: list[str] = []
    extra_skill: str | None = None
    expertise: list[str] = []
    fighting_style: str | None = None
    additional_fighting_style: str | None = None
    maneuvers: list[str] = []
    weapon_mastery: list[str] = []
    feats: list[FeatChoice] = []
    equipment: Equipment = Equipment()
    features: list[str] = []
    apl: list[dict[str, Any]] | None = None


class PartySpec(_Spec):
    """A party: each member's build file, relative to the party file, and the
    condition on which the party retreats, `None` for never."""

    members: list[str]
    retreat_when: str | None = None
