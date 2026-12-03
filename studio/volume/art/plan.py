"""Art direction in normalized organic-motion time. No executable input."""

from typing import Literal, Annotated
from pydantic import Field, model_validator
from ..spec import Spec, Unit, Tone, Material, Layer
from ..motion.plan import Choreography, Vector

Profile = Literal[
    "Cinematic Pixel Art",
    "Dark Fantasy",
    "Stylized Action",
    "Retro",
    "Minimalist",
    "High Detail",
]
Expression = Literal[
    "Grounded", "Powerful", "Elegant", "Fatigued", "Fearful", "Confident"
]
Kind = Literal[
    "trail",
    "charge",
    "fire",
    "lightning",
    "projectile",
    "sparks",
    "dust",
    "shockwave",
    "shield",
]
Socket = Literal[
    "weapon_tip", "right_hand", "left_hand", "left_foot", "right_foot", "root"
]
EventName = Literal[
    "anticipation_start",
    "attack_start",
    "weapon_swing",
    "impact",
    "spell_charge",
    "spell_release",
    "projectile_spawn",
    "shield_activate",
    "foot_contact",
    "landing",
    "recovery_start",
]


class Cue(Spec):
    event: EventName
    time: Unit
    span: float = Field(default=0.18, gt=0, le=1)
    kind: Kind
    attachment: Socket = "right_hand"
    seed: int = Field(default=0, ge=0, le=2**31 - 1)
    color: Tone = "#ffd685"
    strength: Unit = 1
    space: Literal["attached", "world", "bone"] = "attached"
    offset: Vector = (0, 0, 0)
    velocity: Vector = (0, 0, 0)
    acceleration: Vector = (0, 0, 0)
    depth: Literal["test", "behind", "foreground"] = "test"
    size_curve: tuple[
        Annotated[float, Field(ge=0, le=2)], Annotated[float, Field(ge=0, le=2)]
    ] = (1, 1)
    opacity_curve: tuple[Unit, Unit] = (1, 1)
    ramp: tuple[Tone, Tone, Tone, Tone] | None = None
    gravity: float = Field(default=0, ge=-400, le=400)
    turbulence: float = Field(default=1, ge=0, le=5)
    light: Unit = 0.6


class Accent(Spec):
    phase: str = Field(min_length=1, max_length=40)
    gesture: float = Field(default=1, ge=0, le=2)
    lean: float = Field(default=0, ge=-20, le=20)
    gaze: float = Field(default=0, ge=-20, le=20)


class Retouch(Spec):
    """Snap a palette mark to a visible socket-relative surface at a chosen resolution."""

    attachment: Socket
    offset: Vector = (0, 0, 0)
    layer: Layer
    material: Material
    level: Unit = 1
    time: Unit = 0
    span: float = Field(default=1, gt=0, le=1)
    size: int = Field(default=96, ge=16, le=256)


class Art(Spec):
    profile: Profile = "Cinematic Pixel Art"
    expression: Expression = "Grounded"
    pose: Unit = 0.75
    timing: Unit = 0.8
    impact: Unit = 1
    deform: Unit = 0.6
    smear: Unit = 0.8
    particles: Unit = 0.65
    lighting: Unit = 0.8
    rim: Unit = 0.55
    outline: Unit = 0.35
    palette_steps: Literal[0, 3, 4, 5, 6, 7] = 0
    stabilize: Unit = 0.65
    shadow: Unit = 0.55
    exposure: Literal["ones", "twos", "mixed"] = "mixed"
    element: Literal["fire", "lightning"] = "fire"
    accents: list[Accent] = Field(default_factory=list, max_length=12)
    retouches: list[Retouch] = Field(default_factory=list, max_length=24)
    events: list[Cue] | None = Field(default=None, max_length=16)


class Performance(Spec):
    version: Literal["artistic-motion/1"] = "artistic-motion/1"
    base: Choreography
    art: Art


class ArtReview(Spec):
    observation: str = Field(max_length=1000)
    accent: Accent | None = None
    event_index: int | None = Field(default=None, ge=0, le=15)
    revised_event: Cue | None = None
    adjustments: dict[
        Literal[
            "pose",
            "timing",
            "impact",
            "deform",
            "smear",
            "particles",
            "lighting",
            "rim",
            "stabilize",
            "shadow",
        ],
        Unit,
    ] = Field(default_factory=dict)

    @model_validator(mode="after")
    def valid_event_pair(self):
        if (self.event_index is None) != (self.revised_event is None):
            raise ValueError("Supply both an event index and a revised event")
        return self


# Pose amplitude, timing contrast, flexible shape, ink trail, light, palette steps.
PROFILES = {
    "Cinematic Pixel Art": (0.85, 0.85, 0.75, 0.75, 1.0, 5),
    "Dark Fantasy": (1.1, 1.1, 0.6, 0.75, 1.15, 5),
    "Stylized Action": (1.35, 1.2, 1.25, 1.15, 0.85, 5),
    "Retro": (0.72, 0.95, 0.45, 0.48, 0.52, 3),
    "Minimalist": (0.72, 0.65, 0.35, 0.3, 0.30, 3),
    "High Detail": (0.85, 0.68, 0.8, 0.63, 1.05, 7),
}


def direct(base, art):
    if art.events is not None:
        return Performance(base=base, art=art)
    events = []

    def cue(event, t, span, kind, socket, color, **args):
        if span <= 0:
            return
        events.append(
            Cue(
                event=event,
                time=max(0, min(1, t)),
                span=span,
                kind=kind,
                attachment=socket,
                color=color,
                seed=len(events) * 191,
                **args,
            )
        )

    phases = {b.phase: b.t for b in base.beats}
    magic = "#ff9953" if art.element == "fire" else "#81c9ff"
    if "gather" in phases:
        release = phases.get("release", phases.get("focus", 0.7))
        cue(
            "spell_charge",
            phases["gather"] * 0.65,
            release - phases["gather"] * 0.65,
            "charge",
            "left_hand",
            magic,
            offset=(-5, 12, 10),
            light=1,
        )
        if "release" in phases:
            cue(
                "spell_release",
                release,
                0.24,
                art.element,
                "left_hand",
                magic,
                space="world",
                offset=(-5, 12, 10),
                velocity=(-49, 32, 59),
                light=1,
            )
    if "wind-up" in phases and "impact" in phases:
        cue(
            "weapon_swing",
            phases["wind-up"],
            min(
                0.4,
                phases.get("carry", phases["impact"] + 0.1) - phases["wind-up"] + 0.04,
            ),
            "trail",
            "weapon_tip",
            "#ffda88",
            light=0,
        )
    if "block" in phases:
        cue(
            "shield_activate",
            phases["block"] - 0.14,
            0.29,
            "shield",
            "left_hand",
            "#8ad5da",
        )
    if "touch" in phases:
        cue(
            "landing",
            phases["touch"],
            0.23,
            "shockwave",
            "right_foot",
            "#cdbda8",
            space="world",
            light=0,
        )
    for b in base.beats:
        if b.impact and b.phase in ("impact", "catch"):
            socket = (
                "right_foot"
                if b.phase == "catch"
                else "weapon_tip"
                if "wind-up" in phases
                else "root"
            )
            cue(
                "impact",
                b.t,
                0.18,
                "dust" if socket == "right_foot" else "sparks",
                socket,
                "#ecc690",
                space="world",
                gravity=-90,
                light=0.2,
            )
    if base.gait:
        for t, foot in ((0, "left_foot"), (0.5, "right_foot")):
            cue(
                "foot_contact",
                t,
                0.18,
                "dust",
                foot,
                "#baa68b",
                space="world",
                strength=0.58,
                light=0,
            )
    return Performance(base=base, art=art.model_copy(update={"events": events}))


def playback(performance, loop):
    from ..motion.plan import playback_plan

    source = direct(performance.base, performance.art)
    closed = playback_plan(source.base, loop)
    if closed is source.base:
        return source
    scale = closed.beats[len(source.base.beats) - 1].t
    cues = [
        c.model_copy(update={"time": c.time * scale, "span": c.span * scale})
        for c in source.art.events
    ]
    return Performance(base=closed, art=source.art.model_copy(update={"events": cues}))
