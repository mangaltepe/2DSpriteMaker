"""Bounded task-space choreography. Position targets are centimetres, rotations degrees."""

from typing import Annotated, Literal
from pydantic import Field, model_validator
from ..spec import Spec, Unit

Scalar = Annotated[float, Field(ge=-150, le=150)]
Vector = tuple[Scalar, Scalar, Scalar]
Personality = Literal["Natural", "Confident", "Heavy", "Tired", "Alert", "Agile"]


class Controls(Spec):
    personality: Personality = "Natural"
    weight: float = Field(default=1, ge=0.5, le=1.6)
    anticipation: float = Field(default=1, ge=0.5, le=1.5)
    follow_through: float = Field(default=1, ge=0, le=1.5)
    secondary: float = Field(default=1, ge=0, le=1.8)
    grounding: Unit = 1
    momentum: Unit = 0
    adaptive_reach: Unit = 0
    balance: Unit = 0
    pole_stability: Unit = 0


Rate = Annotated[float, Field(ge=-800, le=800)]
Velocity = tuple[Rate, Rate, Rate]


class Tangents(Spec):
    """Channel velocities per unit of normalized clip time."""

    root: Velocity | None = None
    torso: Velocity | None = None
    gaze: Velocity | None = None
    right: Velocity | None = None
    left: Velocity | None = None


class Beat(Spec):
    t: Unit
    phase: str = Field(min_length=1, max_length=40)
    root: Vector = (0, -5, 0)
    support: float = Field(default=0, ge=-1, le=1)  # positive = right
    torso: Vector = (4, 0, 0)
    gaze: Vector = (0, 0, 0)
    right: Vector = (8, -37, 10)
    left: Vector = (-8, -35, 12)
    wrist: Vector = (0, 0, 0)  # desired world-space weapon orientation
    tension: Unit = 0.16  # 1 explicitly stops at this pose
    tangents: Tangents | None = None
    impact: Unit = 0


class Step(Spec):
    side: Literal["L", "R"]
    start: float = Field(ge=-0.5, le=1)
    end: Unit
    offset: Vector = (0, 0, 0)  # final horizontal displacement
    lift: float = Field(default=10, ge=0, le=50)

    @model_validator(mode="after")
    def order(self):
        if self.end <= self.start or self.offset[1] != 0:
            raise ValueError("Step needs a positive swing interval and a ground target")
        if self.start < 0 and (
            any(self.offset) or self.end <= 0 or self.end - self.start >= 1
        ):
            raise ValueError(
                "A swing already in flight must have a stationary landing target"
            )
        return self


class Gait(Spec):
    distance: float = Field(ge=12, le=116)
    stance: float = Field(ge=0.32, le=0.72)
    lift: float = Field(ge=4, le=42)
    arm_swing: float = Field(default=20, ge=5, le=50)


Angle = Annotated[float, Field(ge=0, le=165)]


class JointLimits(Spec):
    knee: tuple[Angle, Angle] = (2, 153)
    elbow: tuple[Angle, Angle] = (8, 148)

    @model_validator(mode="after")
    def ordered(self):
        if any(low >= high for low, high in (self.knee, self.elbow)):
            raise ValueError("Minimum joint bend must be below the maximum")
        return self


class FootKey(Spec):
    t: Unit
    offset: Vector
    pitch: float = Field(default=0, ge=-45, le=45)
    contact: bool = True


class FootTrack(Spec):
    side: Literal["L", "R"]
    keys: list[FootKey] = Field(min_length=2,max_length=32)

    @model_validator(mode="after")
    def ordered(self):
        if self.keys[0].t != 0 or self.keys[-1].t != 1 or any(b.t <= a.t for a,b in zip(self.keys,self.keys[1:])):
            raise ValueError("Foot keys must span 0 to 1 in increasing order")
        return self


class Choreography(Spec):
    version: Literal["organic/1"] = "organic/1"
    action: str = Field(min_length=1, max_length=64)
    duration: float = Field(default=1, ge=0.25, le=6)
    periodic: bool = False
    controls: Controls = Field(default_factory=Controls)
    limits: JointLimits = Field(default_factory=JointLimits)
    beats: list[Beat] = Field(min_length=2, max_length=32)
    gait: Gait | None = None
    spring_start: tuple[float,float,float,float,float,float,float,float] | None = None
    spring_end: tuple[float,float,float,float,float,float,float,float] | None = None
    travel_start: float = Field(default=0,ge=-10000,le=10000)
    travel_end: float = Field(default=0,ge=-10000,le=10000)
    foot_tracks: list[FootTrack] = Field(default_factory=list,max_length=2)
    steps: list[Step] = Field(default_factory=list, max_length=12)

    @model_validator(mode="after")
    def validate_score(self):
        if (
            self.beats[0].t != 0
            or self.beats[-1].t != 1
            or any(b.t - a.t < 0.009 for a, b in zip(self.beats, self.beats[1:]))
        ):
            raise ValueError("Pose times must span 0 to 1 and increase")
        if self.periodic:
            a, b = self.beats[0], self.beats[-1]
            if a.model_dump(exclude={"t", "phase"}) != b.model_dump(
                exclude={"t", "phase"}
            ):
                raise ValueError("Loop endpoints need matching channels")
        if self.foot_tracks and (self.gait or self.steps or self.periodic or len({f.side for f in self.foot_tracks}) != len(self.foot_tracks)):
            raise ValueError('Explicit foot tracks require a nonperiodic score without gait or steps')
        if self.gait and self.steps:
            raise ValueError("Choose a gait or authored footsteps")
        for side in "LR":
            steps = [s for s in self.steps if s.side == side]
            if any(b.start < a.end for a, b in zip(steps, steps[1:])):
                raise ValueError("Overlapping steps")
            if (
                self.periodic
                and steps
                and steps[0].start < 0
                and steps[-1].end > 1 + steps[0].start
            ):
                raise ValueError("Overlapping steps across the loop boundary")
            if self.periodic and any(
                abs(sum(s.offset[i] for s in steps)) > 0.001 for i in (0, 2)
            ):
                raise ValueError("Cyclic steps must return to their origin")
        return self


class Direction(Spec):
    """A director can use a reusable vocabulary item or supply its complete score."""

    action: str = Field(min_length=1, max_length=64)
    score: Choreography | None = None
    personality: Personality = "Natural"


def playback_plan(plan, loop):
    """Close one-shot scores for cyclic playback while retaining the editable original."""
    if not loop or plan.periodic:
        return plan
    first, last = plan.beats[0], plan.beats[-1]
    steps = list(plan.steps)
    beats = list(plan.beats)
    offsets = {
        side: tuple(sum(s.offset[i] for s in steps if s.side == side) for i in range(3))
        for side in "LR"
    }
    if first.model_dump(exclude={"t", "phase"}) != last.model_dump(
        exclude={"t", "phase"}
    ) or any(any(o) for o in offsets.values()):
        recovery = 0.80
        beats = [b.model_copy(update={"t": b.t * recovery}) for b in beats]
        beats.append(first.model_copy(update={"t": 1.0, "phase": "return"}))
        steps = [
            s.model_copy(update={"start": s.start * recovery, "end": s.end * recovery})
            for s in steps
        ]
        for side, offset in offsets.items():
            if any(offset):
                steps.append(
                    Step(
                        side=side,
                        start=recovery,
                        end=1,
                        offset=tuple(-n for n in offset),
                        lift=6,
                    )
                )
    return plan.model_copy(update={"periodic": True, "beats": beats, "steps": steps})
