"""Semantic, bounded authoring controls. Lengths in the compiled rig are centimetres."""

from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Spec(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Tone = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Unit = Annotated[float, Field(ge=0, le=1)]
Layer = Literal[
    "anatomy", "face", "hair", "clothes", "armor", "cape", "equipment", "ornament"
]
Material = Literal[
    "skin",
    "hair",
    "cloth",
    "lining",
    "leather",
    "steel",
    "gold",
    "wood",
    "crystal",
    "ink",
    "bone",
]
Profile = Literal[
    "Dark fantasy", "Cinematic", "Stylized RPG", "Retro", "High detail", "Minimalist"
]


class Finish(Spec):
    roughness: Unit = 0.65
    specular: Unit = 0.22
    emission: Unit = 0


class DNA(Spec):
    version: Literal["volume/1"] = "volume/1"
    name: str = Field(min_length=1, max_length=80)
    seed: int = Field(ge=0, le=2**31 - 1)
    build: Literal["sentinel", "arcanist", "scout"]
    headwear: Literal["visor", "hat", "hood", "bare"]
    weapon: Literal["sword", "staff", "dagger"]
    height: float = Field(default=1, ge=0.88, le=1.07)
    breadth: float = Field(default=1, ge=0.78, le=1.22)
    face_width: float = Field(default=1, ge=0.85, le=1.16)
    hair: Literal["swept", "braided", "silver beard"] = "swept"
    cloak: Literal["split", "mantle", "none"] = "split"
    profile: Profile = "Stylized RPG"
    colors: dict[Material, Tone] = Field(default_factory=dict)
    finishes: dict[Material, Finish] = Field(default_factory=dict)
    hidden: set[Layer] = Field(default_factory=set)
    light_yaw: float = Field(default=-38, ge=-180, le=180)
    rim: Unit = 0.32
    outline: Unit = 0.76


Angle = Annotated[float, Field(ge=-135, le=135)]
Joint = Literal[
    "root",
    "spine",
    "head",
    "cloak",
    "Larm",
    "Lelbow",
    "Lhand",
    "Lhip",
    "Lknee",
    "Lfoot",
    "Rarm",
    "Relbow",
    "Rhand",
    "Rhip",
    "Rknee",
    "Rfoot",
]


class PoseKey(Spec):
    t: Unit
    rotation: tuple[Angle, Angle, Angle]


class Intent(Spec):
    version: Literal["volume-motion/1"] = "volume-motion/1"
    action: Literal[
        "Idle",
        "Walk",
        "Run",
        "Jump",
        "Attack",
        "Defend",
        "Cast spell",
        "Hurt",
        "Death",
        "Dodge",
    ]
    reach: float = Field(default=1, ge=0.3, le=1.25)
    anticipation: float = Field(default=0.26, ge=0.12, le=0.42)
    twist: float = Field(default=1, ge=0, le=1.3)
    cycles: int = Field(default=1, ge=1, le=3)

    tracks: dict[
        Joint, Annotated[list[PoseKey], Field(min_length=1, max_length=16)]
    ] = Field(default_factory=dict)

    @model_validator(mode="after")
    def ordered_keys(self):
        for keys in self.tracks.values():
            if any(k.t >= n.t for k, n in zip(keys, keys[1:])):
                raise ValueError("Pose keys must have strictly increasing times")
        return self


def fixture(i, profile="Stylized RPG"):
    specs = [
        (
            "Cinder Vow",
            "sentinel",
            "visor",
            "sword",
            "split",
            "swept",
            1.12,
            {"cloth": "#963b4c", "lining": "#63283f"},
        ),
        (
            "Meridian Seer",
            "arcanist",
            "hat",
            "staff",
            "mantle",
            "silver beard",
            0.94,
            {"cloth": "#42519b", "lining": "#308d91", "hair": "#ddd1bb"},
        ),
        (
            "Thorn Courier",
            "scout",
            "hood",
            "dagger",
            "split",
            "braided",
            0.84,
            {"cloth": "#298575", "lining": "#993f46", "leather": "#995733"},
        ),
        (
            "Ivory Dragoon",
            "sentinel",
            "bare",
            "staff",
            "mantle",
            "braided",
            1.02,
            {"cloth": "#426275", "steel": "#d9ba94", "hair": "#b6624a"},
        ),
        (
            "Saffron Witch",
            "arcanist",
            "hood",
            "dagger",
            "none",
            "swept",
            0.89,
            {"cloth": "#a15e3e", "lining": "#5d3c69", "hair": "#423950"},
        ),
    ]
    name, build, head, weapon, cloak, hair, breadth, colors = specs[i % 5]
    return DNA(
        name=name,
        seed=139 + i * 73,
        build=build,
        headwear=head,
        weapon=weapon,
        cloak=cloak,
        hair=hair,
        breadth=breadth,
        colors=colors,
        profile=profile,
    )


def read_dna(data):
    if data.get("version") == "character-dna/2":
        from .design.spec import DesignDNA

        return DesignDNA.model_validate(data)
    return DNA.model_validate(data)
