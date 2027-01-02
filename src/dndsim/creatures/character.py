"""`Character` — a player character, and the Builder that assembles one from
the imported class, species, background and feats.

The Builder holds every rule a build's choices are checked against and
derives the numbers: ability scores, hit points, speed, size, proficiencies
and the equipment's AC. It takes records, never names. `docs/decisions.md`
§ w2f, § w4h, § w4m.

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
from dndsim.creatures.resources import hit_point_dice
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

    __slots__ = (
        "background",
        "character_class",
        "feats",
        "raised",
        "species",
        "subclass",
    )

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
        raised: Mapping[str, Ability] | None = None,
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
        self.raised = MappingProxyType(dict(raised or {}))
        """The ability each of them raised by 1, by the feat's name."""
        self.resources.add(hit_point_dice(character_class.hit_die))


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
        self._background_feat: Feat | None = None
        self._class_skills = False
        self._extra_skill = False
        # Each skill proficiency by the level it is had from, and each Expertise
        # a feat gives: its level, the skill, the feat, and whether a skill that
        # has Expertise already may be chosen.
        self._learned: dict[str, int] = {}
        self._deepened: list[tuple[int, str, str, bool]] = []
        self._expertise: tuple[tuple[int, str], ...] = ()
        self._saves = set(character_class.saving_throws)
        self._raised: dict[str, Ability] = {}
        self._subclass: str | None = None
        self._subclass_skills = False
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
        self._learn(1, (chosen,), species.skills, f"a {species.name}")
        self._species_skill = chosen
        return self

    def origin_feat(self, feat: Feat, skills: Iterable[str] = ()) -> Self:
        """The Origin feat the species grants beside the background's, and the
        `skills` chosen for it. Needs the species first."""
        species = self._chosen_species()
        if not species.origin_feat:
            raise self._fail(f"a {species.name} chooses no Origin feat")
        if feat.category is not FeatCategory.ORIGIN:
            raise self._fail(f"{feat.name} is not an Origin feat")
        self._learn(1, skills, feat.skills, feat.name)
        self._origin_feat = feat
        return self

    def _chosen_species(self) -> Species:
        if self._species is None:
            raise self._fail("choose the species first")
        return self._species

    def _learn(
        self,
        level: int,
        skills: Iterable[str],
        choice: SkillChoice | None,
        whose: str,
        *,
        deepens: bool = False,
    ) -> None:
        """Gain proficiency at `level` in the `skills` picked from the `choice`
        that `whose` offers. With `deepens`, one it is proficient in already
        gains Expertise instead."""
        picked = tuple(skills)
        if choice is None:
            if picked:
                raise self._fail(f"{whose} chooses no skill")
            return
        if len(set(picked)) != len(picked) or len(picked) != choice.count:
            raise self._fail(
                f"{whose} chooses {choice.count} different skills, got {list(picked)}"
            )
        options = SKILLS if choice.options is None else choice.options
        for chosen in picked:
            if chosen not in options:
                raise self._fail(
                    f"{whose} chooses from {sorted(options)}, not {chosen}"
                )
            if chosen not in self._learned:
                self._learned[chosen] = level
            elif deepens:
                self._deepened.append((level, chosen, whose, True))
            else:
                raise self._fail(f"{self._name} is already proficient in {chosen}")

    def background(
        self,
        background: Background,
        increases: Mapping[Ability, int],
        feat: Feat,
        skills: Iterable[str] = (),
    ) -> Self:
        """The background, how its three abilities are increased, its Origin
        `feat`, and the `skills` chosen for that feat."""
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
        if feat.name != background.feat:
            raise self._fail(
                f"{background.name} grants {background.feat}, not {feat.name}"
            )
        self._increase(increases, background.name)
        self._learned |= dict.fromkeys(background.skills, 1)
        self._learn(1, skills, feat.skills, feat.name)
        self._background = background
        self._background_feat = feat
        return self

    def skills(self, chosen: Iterable[str]) -> Self:
        """The class's skill choices. Needs the background first."""
        if self._background is None:
            raise self._fail("choose the background before the class skills")
        self._learn(1, chosen, self._class.skills, f"a {self._class.name}")
        self._class_skills = True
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
        for taught in self._class.subclass_skills.get(name, ()):
            self._learned.setdefault(taught, self._class.subclass_level)
        return self

    def subclass_skills(self, chosen: Iterable[str]) -> Self:
        """The skills the subclass lets its character choose. Needs the subclass
        and every skill of level 1 first."""
        cls = self._class
        name = self._subclass or cls.name
        choice = cls.subclass_skill_choices.get(name)
        self._learn(cls.subclass_level, chosen, choice, f"a {name}")
        self._subclass_skills = True
        return self

    def extra_skill(self, chosen: str) -> Self:
        """The one more skill of its list a feature of the class gives. Needs
        every skill of level 1 first."""
        cls = self._class
        level = cls.extra_skill_level
        if level is None or self._level < level:
            raise self._fail(f"a level {self._level} {cls.name} chooses no extra skill")
        self._learn(level, (chosen,), replace(cls.skills, count=1), f"a {cls.name}")
        self._extra_skill = True
        return self

    def expertise(self, chosen: Iterable[str]) -> Self:
        """The skills the class's Expertise is in, in the order its levels give
        them. `build()` checks the proficiency."""
        names = tuple(chosen)
        due = [
            (level, choice.options)
            for level, choice in self._class.expertise
            if level <= self._level
            for _ in range(choice.count)
        ]
        if len(names) != len(due):
            raise self._fail(
                f"a level {self._level} {self._class.name} has Expertise in "
                f"{len(due)} skills, got {list(names)}"
            )
        for name, (_, options) in zip(names, due, strict=True):
            if options is not None and name not in options:
                raise self._fail(
                    f"a {self._class.name}'s Expertise is in one of "
                    f"{sorted(options)}, not {name}"
                )
        self._expertise = tuple(
            (level, name) for name, (level, _) in zip(names, due, strict=True)
        )
        return self

    def _expert_skills(self) -> frozenset[str]:
        """Every skill the character has Expertise in, each choice checked against
        what it was proficient in, and expert in, at the level that gave it."""
        whose = self._class.name
        grants = [(level, name, whose, False) for level, name in self._expertise]
        expert: set[str] = set()
        for level, name, source, again in sorted(
            [*grants, *self._deepened], key=lambda grant: grant[0]
        ):
            if self._learned.get(name, level + 1) > level:
                raise self._fail(
                    f"{source} gives Expertise at level {level} in a skill "
                    f"{self._name} is proficient in, not {name}"
                )
            if name in expert and not again:
                raise self._fail(f"{self._name} already has Expertise in {name}")
            expert.add(name)
        return frozenset(expert)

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
        skills: Iterable[str] = (),
        expertise: str | None = None,
    ) -> Self:
        """The feat an Ability Score Improvement feature grants at `level`.

        `increases` is the choice of a feat that offers one: the Ability Score
        Improvement feat's, or the 1 a feat adds to one of several abilities.
        `mastery` is the weapon the Weapon Master feat masters; proficiency
        with it is checked by `build()`. `skills` are those chosen for it, and
        `expertise` the skill of one that gives Expertise. Call in level order,
        after every skill the class and subclass give.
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
        self._learn(level, skills, feat.skills, feat.name, deepens=feat.deepens)
        if (expertise is not None) is not feat.expertise:
            raise self._fail(
                f"{feat.name} names the skill it gives Expertise in"
                if expertise is None
                else f"{feat.name} gives no Expertise, in {expertise} or another"
            )
        if expertise is not None:
            self._deepened.append((level, expertise, feat.name, False))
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
            if feat.saving_throw:
                if ability in self._saves:
                    raise self._fail(
                        f"{feat.name} is for an ability without the saving throw "
                        f"proficiency, not {ability.value}"
                    )
                self._saves.add(ability)
            self._raised[feat.name] = ability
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
        if not self._class_skills:
            raise self._fail(f"a {cls.name} chooses {cls.skills.count} skills")
        if self._level >= cls.subclass_level and self._subclass is None:
            raise self._fail(f"a level {self._level} {cls.name} has a subclass")
        self._check_species_choices(species)
        offered = cls.subclass_skill_choices.get(self._subclass or "")
        if offered is not None and not self._subclass_skills:
            raise self._fail(f"a {self._subclass} chooses its skills, {offered.count}")
        extra = cls.extra_skill_level
        if extra is not None and self._level >= extra and not self._extra_skill:
            raise self._fail(f"a level {self._level} {cls.name} chooses an extra skill")
        gives = any(level <= self._level for level, _ in cls.expertise)
        if gives and not self._expertise:
            raise self._fail(f"a level {self._level} {cls.name} names its Expertise")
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
        feats = self.feats
        records = [feat for _, feat in self._feats] + self._styles()
        origin = (self._background_feat, self._origin_feat)
        records += [feat for feat in origin if feat is not None]
        for record in records:
            if not record.repeatable and feats.count(record.name) > 1:
                raise self._fail(f"{record.name} is taken twice and is not repeatable")
        max_hp += self._level * (
            species.hit_points_per_level
            + sum(feat.hit_points_per_level for feat in records)
        )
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
            saving_throws=frozenset(self._saves),
            skills=frozenset(self._learned),
            expertise=self._expert_skills(),
            trained_weapons=frozenset(
                w.name for w in (*self._armoury, *self._makes) if self._trained_with(w)
            ),
            mastered_weapons=frozenset(w.name for w in (*masteries, *self._makes)),
        )
        return Character(
            name=self._name,
            stats=stats,
            position=position,
            character_class=cls,
            subclass=self._subclass,
            species=species,
            background=background,
            feats=tuple(feats),
            raised=self._raised,
            weapon=self._weapon,
            off_hand=self._off_hand,
            carried=self._carried,
            ammunition=self._ammunition,
            makes=self._makes,
            armour=self._worn(records),
            shield=self._shield,
        )

    def _worn(self, feats: Iterable[Feat]) -> Armour:
        """The armour, with the Dexterity one of `feats` lets Medium armor add."""
        armour = self._armour
        caps = [
            feat.medium_dexterity_cap
            for feat in feats
            if feat.medium_dexterity_cap is not None
        ]
        if not caps or _training(armour) is not ArmourTraining.MEDIUM:
            return armour
        return replace(armour, abilities=((Ability.DEXTERITY, max(caps)),))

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
