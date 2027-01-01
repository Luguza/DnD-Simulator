"""`Character` — a player character, and the Builder that assembles one from
the imported class, species, background and feats.

The Builder holds every rule a build's choices are checked against and
derives the numbers: ability scores, hit points, speed, size, proficiencies
and the equipment's AC. It takes records, never names. `docs/decisions.md`
§ w2f, § w4h.

XPHB (2024) "Creating a Character" (Steps 2-5), "Hit Points" (Fixed Hit
Points by Class), "Equipment" (Armor Training, Weapon Proficiency, Versatile),
"Feats" (Ability Score Improvement).
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace
from types import MappingProxyType
from typing import Final, Self

from dndsim.content.backgrounds import Background
from dndsim.content.classes import SKILLS, ArmourTraining, CharacterClass, SkillChoice
from dndsim.content.feats import Feat, FeatCategory, Prerequisite
from dndsim.content.species import Species
from dndsim.core.errors import DndSimError
from dndsim.core.geometry import Cell
from dndsim.creatures.creature import Creature
from dndsim.creatures.stats import UNARMOURED, Armour, StatBlock, Weapon
from dndsim.rules.constants import ability_modifier
from dndsim.rules.enums import Ability, CreatureType, Size, WeaponProperty

__all__ = ["ABILITY_SCORE_IMPROVEMENT", "BuildError", "Character", "CharacterBuilder"]

ABILITY_SCORE_IMPROVEMENT: Final = "Ability Score Improvement"
"""The feat that raises one score by 2 or two by 1."""

WEAPON_MASTER: Final = "Weapon Master"
"""The feat that masters a kind of weapon beside the class's
(`docs/decisions.md` § w4b)."""

MAX_ABILITY_SCORE: Final = 20
"""XPHB "Feats" -> Ability Score Improvement: "can't increase an ability
score above 20"; "Background Ability Scores" likewise."""

HEAVY_ARMOUR_SPEED_PENALTY_FT: Final = 10
"""XPHB "Equipment" -> Armor table, Strength column."""

_ASI_PATTERNS: Final = ((2,), (1, 1))


class BuildError(DndSimError, ValueError):
    """A build that is not a character the rules allow, or not one this
    simulator can yet express. Raised at load, naming the choice."""


def _training(armour: Armour) -> ArmourTraining:
    """Which training `armour` needs, read off the shape its named constructor
    gave it."""
    if not armour.abilities:
        return ArmourTraining.HEAVY
    ((_, cap),) = armour.abilities
    return ArmourTraining.LIGHT if cap is None else ArmourTraining.MEDIUM


class Character(Creature):
    """A player character: a `Creature` that remembers what it was built from.

    Makes death saving throws. Build one with `CharacterBuilder`.
    """

    __slots__ = ("background", "character_class", "feats", "species", "subclass")

    def __init__(
        self,
        *,
        name: str,
        stats: StatBlock,
        position: Cell,
        character_class: CharacterClass,
        subclass: str | None,
        species: Species,
        background: Background,
        feats: tuple[str, ...],
        weapon: Weapon | None = None,
        off_hand: Weapon | None = None,
        carried: Mapping[Weapon, int] | None = None,
        ammunition: Mapping[str, int] | None = None,
        makes: Iterable[Weapon] = (),
        armour: Armour = UNARMOURED,
        shield: bool = False,
    ) -> None:
        super().__init__(
            name=name,
            stats=stats,
            position=position,
            weapon=weapon,
            off_hand=off_hand,
            carried=carried,
            ammunition=ammunition,
            makes=makes,
            armour=armour,
            shield=shield,
            player_character=True,
        )
        self.character_class = character_class
        self.subclass = subclass
        self.species = species
        self.background = background
        self.feats = feats
        """Every feat the character has, its Origin feats first, then by the
        level it was taken at."""


class CharacterBuilder:
    """Assembles a `Character` one choice at a time; `build()` makes it.

    Each method checks its choice against the records it is given and raises
    `BuildError` for one the rules do not allow. `build()` raises for a
    choice the character's level owes and was not made.
    """

    def __init__(
        self,
        name: str,
        character_class: CharacterClass,
        level: int,
        abilities: Mapping[Ability, int],
    ) -> None:
        if not 1 <= level <= 12:
            raise BuildError(f"{name}: level {level} is outside 1-12")
        missing = [a.value for a in Ability if a not in abilities]
        if missing:
            raise BuildError(f"{name}: no score for {missing}")
        for ability, score in abilities.items():
            if not 3 <= score <= 18:
                raise BuildError(
                    f"{name}: a {ability.value} of {score} is no score character "
                    "creation produces (3-18)"
                )
        self._name = name
        self._class = character_class
        self._level = level
        self._scores = dict(abilities)
        self._species: Species | None = None
        self._size: Size | None = None
        self._lineage: str | None = None
        self._species_skill: str | None = None
        self._origin_feat: Feat | None = None
        self._background: Background | None = None
        self._skills: frozenset[str] | None = None
        self._subclass: str | None = None
        self._subclass_skill: str | None = None
        self._feats: list[tuple[int, Feat]] = []
        self._fighting_style: Feat | None = None
        self._additional_style: Feat | None = None
        self._maneuvers: tuple[str, ...] = ()
        self._masteries: tuple[Weapon, ...] = ()
        self._feat_masteries: tuple[Weapon, ...] = ()
        self._weapon: Weapon | None = None
        self._off_hand: Weapon | None = None
        self._carried: dict[Weapon, int] = {}
        self._ammunition: dict[str, int] = {}
        self._armour: Armour = UNARMOURED
        self._shield = False
        self._armoury: tuple[Weapon, ...] = ()
        self._makes: tuple[Weapon, ...] = ()

    def _fail(self, message: str) -> BuildError:
        return BuildError(f"{self._name}: {message}")

    def _increase(self, increases: Mapping[Ability, int], why: str) -> None:
        for ability, amount in increases.items():
            raised = self._scores[ability] + amount
            if raised > MAX_ABILITY_SCORE:
                raise self._fail(
                    f"{why} raises {ability.value} to {raised}, above "
                    f"{MAX_ABILITY_SCORE}"
                )
            self._scores[ability] = raised

    # -- origin ---------------------------------------------------------------

    def species(self, species: Species, size: Size | None = None) -> Self:
        """The species, and the size chosen when it offers more than one."""
        if size is None:
            if len(species.sizes) != 1:
                options = sorted(s.value for s in species.sizes)
                raise self._fail(f"a {species.name} chooses its size from {options}")
            (size,) = species.sizes
        elif size not in species.sizes:
            options = sorted(s.value for s in species.sizes)
            raise self._fail(f"a {species.name} is one of {options}, not {size.value}")
        self._species = species
        self._size = size
        return self

    def lineage(self, name: str) -> Self:
        """The option the species offers. Needs the species first."""
        species = self._chosen_species()
        if name not in species.lineages:
            raise self._fail(
                f"a {species.name} chooses from {list(species.lineages)}, not {name!r}"
            )
        self._lineage = name
        return self

    def species_skill(self, chosen: str) -> Self:
        """The skill the species lets its member choose. Needs the species and
        the class skills first."""
        species = self._chosen_species()
        self._check_skill(chosen, species.skills, species.name)
        self._species_skill = chosen
        return self

    def origin_feat(self, feat: Feat) -> Self:
        """The Origin feat the species grants beside the background's. Needs the
        species first."""
        species = self._chosen_species()
        if not species.origin_feat:
            raise self._fail(f"a {species.name} chooses no Origin feat")
        if feat.category is not FeatCategory.ORIGIN:
            raise self._fail(f"{feat.name} is not an Origin feat")
        self._origin_feat = feat
        return self

    def _chosen_species(self) -> Species:
        if self._species is None:
            raise self._fail("choose the species first")
        return self._species

    def _check_skill(self, chosen: str, choice: SkillChoice | None, whose: str) -> None:
        if choice is None:
            raise self._fail(f"a {whose} chooses no skill")
        options = SKILLS if choice.options is None else choice.options
        if chosen not in options:
            raise self._fail(f"a {whose} chooses from {sorted(options)}, not {chosen}")
        if chosen in self._known_skills():
            raise self._fail(f"{self._name} is already proficient in {chosen}")

    def _known_skills(self) -> frozenset[str]:
        """Every skill proficiency chosen or granted so far."""
        single = (self._species_skill, self._subclass_skill)
        return frozenset(skill for skill in single if skill is not None).union(
            () if self._background is None else self._background.skills,
            self._skills or (),
            self._class.subclass_skills.get(self._subclass or "", ()),
        )

    def background(
        self, background: Background, increases: Mapping[Ability, int]
    ) -> Self:
        """The background, and how its three abilities are increased."""
        outside = sorted(a.value for a in increases.keys() - background.abilities)
        if outside:
            allowed = sorted(a.value for a in background.abilities)
            raise self._fail(f"{background.name} increases {allowed}, not {outside}")
        pattern = tuple(sorted(increases.values(), reverse=True))
        if pattern not in background.increases:
            raise self._fail(
                f"{background.name} increases by one of {background.increases}, "
                f"not {pattern}"
            )
        self._increase(increases, background.name)
        self._background = background
        return self

    def skills(self, chosen: Iterable[str]) -> Self:
        """The class's skill choices. Needs the background first."""
        if self._background is None:
            raise self._fail("choose the background before the class skills")
        picked = tuple(chosen)
        choice = self._class.skills
        unknown = sorted(set(picked) - SKILLS)
        if unknown:
            raise self._fail(f"no skills {unknown}")
        if len(set(picked)) != len(picked) or len(picked) != choice.count:
            raise self._fail(
                f"a {self._class.name} chooses {choice.count} different skills, "
                f"got {list(picked)}"
            )
        if choice.options is not None:
            outside = sorted(set(picked) - choice.options)
            if outside:
                raise self._fail(f"a {self._class.name} cannot choose {outside}")
        doubled = sorted(set(picked) & self._background.skills)
        if doubled:
            raise self._fail(f"{self._background.name} already grants {doubled}")
        self._skills = frozenset(picked)
        return self

    # -- what the class levels grant -----------------------------------------

    def subclass(self, name: str) -> Self:
        """The subclass, chosen at the class's subclass level."""
        if self._level < self._class.subclass_level:
            raise self._fail(
                f"a {self._class.name} chooses a subclass at level "
                f"{self._class.subclass_level}, not {self._level}"
            )
        if name not in self._class.subclasses:
            raise self._fail(f"{self._class.name} has no subclass {name!r}")
        self._subclass = name
        return self

    def subclass_skill(self, chosen: str) -> Self:
        """The skill the subclass lets its character choose. Needs the subclass
        and every other skill first."""
        name = self._subclass or self._class.name
        self._check_skill(chosen, self._class.subclass_skill_choices.get(name), name)
        self._subclass_skill = chosen
        return self

    def fighting_style(self, feat: Feat) -> Self:
        """The Fighting Style feat the class's Fighting Style feature grants."""
        level = self._class.fighting_style_level
        if level is None or self._level < level:
            raise self._fail(
                f"a level {self._level} {self._class.name} has no "
                "Fighting Style feature"
            )
        self._check_style(feat)
        self._fighting_style = feat
        return self

    def additional_fighting_style(self, feat: Feat) -> Self:
        """The other Fighting Style feat the subclass grants. Needs the
        subclass first."""
        level = self._additional_style_level()
        if level is None or self._level < level:
            raise self._fail(
                f"a level {self._level} {self._subclass or self._class.name} has no "
                "Additional Fighting Style feature"
            )
        self._check_style(feat)
        self._additional_style = feat
        return self

    def _additional_style_level(self) -> int | None:
        if self._subclass is None:
            return None
        return self._class.additional_styles.get(self._subclass)

    def maneuvers(self, chosen: Iterable[str]) -> Self:
        """The maneuvers the subclass knows, as many as it has learned by this
        level. Needs the subclass first."""
        names, owed = tuple(chosen), self._maneuvers_owed()
        if len(set(names)) != len(names) or len(names) != owed:
            raise self._fail(
                f"a level {self._level} {self._subclass or self._class.name} knows "
                f"{owed} different maneuvers, got {list(names)}"
            )
        self._maneuvers = names
        return self

    def _maneuvers_owed(self) -> int:
        counts = self._class.maneuvers.get(self._subclass or "")
        return 0 if counts is None else counts[self._level - 1]

    def _check_style(self, feat: Feat) -> None:
        if feat.category is not FeatCategory.FIGHTING_STYLE:
            raise self._fail(f"{feat.name} is not a Fighting Style feat")
        self._check_style_class(feat)

    def _check_style_class(self, feat: Feat) -> None:
        if feat.class_name is not None and feat.class_name != self._class.name:
            raise self._fail(f"{feat.name} is a {feat.class_name}'s Fighting Style")

    def feat(
        self,
        level: int,
        feat: Feat,
        increases: Mapping[Ability, int] | None = None,
        mastery: Weapon | None = None,
    ) -> Self:
        """The feat an Ability Score Improvement feature grants at `level`.

        `increases` is the choice of a feat that offers one: the Ability Score
        Improvement feat's, or the 1 a feat adds to one of several abilities.
        `mastery` is the weapon the Weapon Master feat masters; proficiency
        with it is checked by `build()`. Call in level order.
        """
        levels = self._class.ability_score_improvement_levels
        if level not in levels or level > self._level:
            due = [n for n in levels if n <= self._level]
            raise self._fail(
                f"a level {self._level} {self._class.name} takes a feat at "
                f"{due}, not {level}"
            )
        if any(taken == level for taken, _ in self._feats):
            raise self._fail(f"two feats at level {level}")
        if self._feats and self._feats[-1][0] > level:
            raise self._fail("feats are taken in level order")
        self._check_feat(level, feat)
        if feat.name == ABILITY_SCORE_IMPROVEMENT:
            chosen = dict(increases or {})
            if tuple(sorted(chosen.values(), reverse=True)) not in _ASI_PATTERNS:
                raise self._fail(
                    f"level {level} {feat.name} increases one score by 2 or two "
                    f"by 1, got {_named(chosen)}"
                )
            self._increase(chosen, f"level {level} {feat.name}")
        else:
            self._increase_by_feat(feat, increases)
        if (mastery is not None) is not (feat.name == WEAPON_MASTER):
            raise self._fail(
                f"{feat.name} names the weapon it masters"
                if mastery is None
                else f"{feat.name} masters no weapon, not a {mastery.name}"
            )
        if mastery is not None:
            self._check_mastery(mastery)
            self._feat_masteries += (mastery,)
        self._feats.append((level, feat))
        return self

    def _increase_by_feat(
        self, feat: Feat, chosen: Mapping[Ability, int] | None
    ) -> None:
        """The feat's own increase of 1, to its `maximum`, in the one ability it
        names or the one `chosen` of several."""
        options = feat.increases
        if chosen is None and len(options) <= 1:
            chosen = dict.fromkeys(options, 1)
        elif not options:
            raise self._fail(f"{feat.name} increases no ability score")
        elif chosen is None or not (
            len(chosen) == 1
            and chosen.keys() <= options
            and set(chosen.values()) == {1}
        ):
            raise self._fail(
                f"{feat.name} increases one of {sorted(a.value for a in options)} "
                f"by 1, got {_named(chosen or {})}"
            )
        for ability in chosen:
            self._scores[ability] = min(self._scores[ability] + 1, feat.maximum)

    def _check_feat(self, level: int, feat: Feat) -> None:
        if feat.category is FeatCategory.FIGHTING_STYLE:
            style = self._class.fighting_style_level
            if style is None or style > level:
                raise self._fail(
                    f"{feat.name} needs the Fighting Style feature, which a "
                    f"level {level} {self._class.name} lacks"
                )
            self._check_style_class(feat)
        if feat.prerequisites and not any(
            self._meets(level, p) for p in feat.prerequisites
        ):
            raise self._fail(f"level {level}: {feat.name}'s prerequisite is not met")
        if not feat.repeatable and feat.name in self.feats:
            raise self._fail(f"{feat.name} is taken twice and is not repeatable")

    def _meets(self, level: int, prerequisite: Prerequisite) -> bool:
        if prerequisite.spellcasting:
            # Refused for every class (`docs/decisions.md` § w2f).
            raise self._fail(
                "a feat requiring the Spellcasting or Pact Magic feature cannot "
                "be checked yet (docs/decisions.md § w2f)"
            )
        if prerequisite.level is not None and level < prerequisite.level:
            return False
        if any(self._scores[a] < score for a, score in prerequisite.abilities):
            return False
        training = prerequisite.armour_training
        return training is None or training in self._armour_training()

    def _armour_training(self) -> frozenset[ArmourTraining]:
        """The class's armour training and every feat's taken so far."""
        granted = [feat.armour_training for _, feat in self._feats]
        return self._class.armour_training.union(*granted)

    def _trained_with(self, weapon: Weapon) -> bool:
        return self._class.trained_with(weapon) or any(
            entry.covers(weapon)
            for _, feat in self._feats
            for entry in feat.weapon_training
        )

    @property
    def feats(self) -> list[str]:
        """The name of every feat chosen or granted so far, the Origin feats
        first."""
        names = [] if self._background is None else [self._background.feat]
        names += [] if self._origin_feat is None else [self._origin_feat.name]
        names += [style.name for style in self._styles()]
        return names + [feat.name for _, feat in self._feats]

    def _styles(self) -> list[Feat]:
        """The Fighting Style feats the class and the subclass granted."""
        styles = (self._fighting_style, self._additional_style)
        return [style for style in styles if style is not None]

    def masteries(self, weapons: Iterable[Weapon]) -> Self:
        """The kinds of weapon the Weapon Mastery feature is used with, as many
        as the class has at this level. Proficiency with each is checked by
        `build()`."""
        level = self._class.weapon_mastery_level
        if level is None or self._level < level:
            raise self._fail(
                f"a level {self._level} {self._class.name} has no "
                "Weapon Mastery feature"
            )
        chosen = tuple(weapons)
        for weapon in chosen:
            self._check_mastery(weapon)
            if weapon.ranged and not self._class.masters_ranged:
                raise self._fail(
                    f"a {self._class.name}'s Weapon Mastery is for Melee weapons, "
                    f"not a {weapon.name}"
                )
        names = [weapon.name for weapon in chosen]
        if not names or len(set(names)) != len(names):
            raise self._fail(f"Weapon Mastery names different weapons, got {names}")
        owed = self._class.weapon_masteries[self._level - 1]
        if len(names) != owed:
            raise self._fail(
                f"a level {self._level} {self._class.name} masters {owed} kinds of "
                f"weapon, got {names}"
            )
        self._masteries = chosen
        return self

    def _check_mastery(self, weapon: Weapon) -> None:
        if weapon.mastery is None:
            raise self._fail(f"{weapon.name} has no mastery property")

    # -- equipment ------------------------------------------------------------

    def equip(
        self,
        *,
        armoury: Iterable[Weapon],
        weapon: Weapon | None = None,
        two_handed: bool = False,
        off_hand: Weapon | None = None,
        carried: Mapping[Weapon, int] | None = None,
        ammunition: Mapping[str, int] | None = None,
        armour: Armour | None = None,
        shield: bool = False,
    ) -> Self:
        """What the character wields in each hand, carries, wears and carries
        on its arm.

        `armoury` is every weapon its proficiencies are read against.
        `two_handed` holds a Versatile `weapon` in two hands; `off_hand` is
        held in the other. `carried` counts the weapons carried beside, and
        `ammunition` the pieces of each kind. Training with the armour and
        Shield is checked by `build()`, against every feat taken.
        """
        self._armoury = tuple(armoury)
        if weapon is not None:
            if weapon.has(WeaponProperty.TWO_HANDED):
                two_handed = True
            elif two_handed:
                if weapon.versatile_damage is None:
                    raise self._fail(f"{weapon.name} is not held in two hands")
                weapon = replace(weapon, damage=weapon.versatile_damage)
        elif two_handed:
            raise self._fail("nothing is held in two hands")
        if shield and two_handed:
            raise self._fail("a Shield leaves one hand for the weapon")
        if off_hand is not None:
            if two_handed or shield:
                raise self._fail(f"no hand is left to hold {off_hand.name} in")
            if off_hand.has(WeaponProperty.TWO_HANDED):
                raise self._fail(f"{off_hand.name} is held in two hands")
        counts = [*(carried or {}).items(), *(ammunition or {}).items()]
        short = sorted(str(name) for name, n in counts if n < 1)
        if short:
            raise self._fail(f"carries none of {short}")
        self._weapon = weapon
        self._off_hand = off_hand
        self._carried = dict(carried or {})
        self._ammunition = dict(ammunition or {})
        self._armour = UNARMOURED if armour is None else armour
        self._shield = shield
        return self

    def makes(self, weapons: Iterable[Weapon]) -> Self:
        """The weapons its features make for an attack. It may use the mastery
        property of each, beside those it chose (XPHB 136, Psychic Blade)."""
        self._makes = tuple(weapons)
        return self

    # -- the character --------------------------------------------------------

    def build(self, position: Cell) -> Character:
        """The character, at `position`. Raises `BuildError` for a choice its
        level owes and that was not made."""
        cls = self._class
        species, size, background = self._species, self._size, self._background
        if species is None or size is None or background is None:
            raise self._fail("a character has a species and a background")
        if self._skills is None:
            raise self._fail(f"a {cls.name} chooses {cls.skills.count} skills")
        if self._level >= cls.subclass_level and self._subclass is None:
            raise self._fail(f"a level {self._level} {cls.name} has a subclass")
        self._check_species_choices(species)
        if (
            self._subclass in cls.subclass_skill_choices
            and self._subclass_skill is None
        ):
            raise self._fail(f"a {self._subclass} chooses a skill")
        style = cls.fighting_style_level
        if style is not None and self._level >= style and self._fighting_style is None:
            raise self._fail(f"a level {self._level} {cls.name} has a Fighting Style")
        another = self._additional_style_level()
        if (
            another is not None
            and self._level >= another
            and self._additional_style is None
        ):
            raise self._fail(
                f"a level {self._level} {self._subclass} has an additional "
                "Fighting Style"
            )
        if self._maneuvers_owed() and not self._maneuvers:
            raise self._fail(
                f"a level {self._level} {self._subclass} names its maneuvers"
            )
        mastery = cls.weapon_mastery_level
        if mastery is not None and self._level >= mastery and not self._masteries:
            raise self._fail(f"a level {self._level} {cls.name} names its masteries")
        owed = [n for n in cls.ability_score_improvement_levels if n <= self._level]
        taken = [level for level, _ in self._feats]
        if taken != owed:
            raise self._fail(f"a level {self._level} {cls.name} takes a feat at {owed}")

        training = self._armour_training()
        if self._armour is not UNARMOURED and _training(self._armour) not in training:
            raise self._fail(f"{self._name} is not trained with {self._armour.name}")
        if self._shield and ArmourTraining.SHIELD not in training:
            raise self._fail(f"{self._name} is not trained with Shields")
        masteries = self._masteries + self._feat_masteries
        for weapon in masteries:
            if not self._trained_with(weapon):
                raise self._fail(f"{self._name} is not proficient with {weapon.name}")

        scores = MappingProxyType(dict(self._scores))
        constitution = ability_modifier(scores[Ability.CONSTITUTION])
        faces = cls.hit_die.sides
        # Level 1 takes the die's maximum, each later level the fixed value.
        max_hp = (
            faces + constitution + (self._level - 1) * (faces // 2 + 1 + constitution)
        )
        max_hp += self._level * species.hit_points_per_level
        speed = species.lineage_speeds.get(self._lineage or "", species.speed_ft)
        needed = self._armour.strength_requirement
        if needed is not None and scores[Ability.STRENGTH] < needed:
            speed -= HEAVY_ARMOUR_SPEED_PENALTY_FT
        stats = StatBlock(
            abilities=scores,
            max_hp=max(max_hp, 1),
            level=self._level,
            speed_ft=speed,
            size=size,
            # XPHB "Species Descriptions" -> Creature Type; `docs/decisions.md` § w3p.
            creature_type=CreatureType.HUMANOID,
            saving_throws=cls.saving_throws,
            skills=self._known_skills(),
            trained_weapons=frozenset(
                w.name for w in (*self._armoury, *self._makes) if self._trained_with(w)
            ),
            mastered_weapons=frozenset(w.name for w in (*masteries, *self._makes)),
        )
        feats = self.feats
        records = [feat for _, feat in self._feats] + self._styles()
        records += [] if self._origin_feat is None else [self._origin_feat]
        for record in records:
            if not record.repeatable and feats.count(record.name) > 1:
                raise self._fail(f"{record.name} is taken twice and is not repeatable")
        return Character(
            name=self._name,
            stats=stats,
            position=position,
            character_class=cls,
            subclass=self._subclass,
            species=species,
            background=background,
            feats=tuple(feats),
            weapon=self._weapon,
            off_hand=self._off_hand,
            carried=self._carried,
            ammunition=self._ammunition,
            makes=self._makes,
            armour=self._armour,
            shield=self._shield,
        )

    def _check_species_choices(self, species: Species) -> None:
        if species.lineages and self._lineage is None:
            raise self._fail(
                f"a {species.name} chooses its lineage from {list(species.lineages)}"
            )
        if species.skills is not None and self._species_skill is None:
            raise self._fail(f"a {species.name} chooses a skill")
        if species.origin_feat and self._origin_feat is None:
            raise self._fail(f"a {species.name} chooses an Origin feat")


def _named(increases: Mapping[Ability, int]) -> dict[str, int]:
    return {ability.value: amount for ability, amount in increases.items()}
