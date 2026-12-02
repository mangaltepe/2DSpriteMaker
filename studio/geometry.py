"""Validated, palette-indexed local geometry and forward kinematics."""

from math import acos, atan2, cos, hypot, sin, radians
from typing import Annotated, Literal
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from pydantic import BaseModel, ConfigDict, Field, model_validator

N = Annotated[float, Field(ge=-512, le=512, allow_inf_nan=False)]
Point = tuple[N, N]
Color = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9_]{1,40}$")]
Direction = Literal["Front", "Side", "Back", "Three-quarter"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Shape(Model):
    type: Literal[
        "pixel",
        "cluster",
        "line",
        "polygon",
        "rectangle",
        "ellipse",
        "curve",
        "patch",
        "texture",
        "mask",
    ]
    color: str = "a"
    points: list[Point] = Field(default_factory=list, max_length=128)
    rows: list[Annotated[str, Field(max_length=96)]] = Field(
        default_factory=list, max_length=96
    )

    @model_validator(mode="after")
    def geometry(self):
        n = len(self.points)
        if self.type in ("patch", "texture", "mask"):
            if (
                n != 1
                or not self.rows
                or not self.rows[0]
                or len({len(r) for r in self.rows}) != 1
            ):
                raise ValueError("Raster shapes need one origin and rectangular rows")
        elif self.rows:
            raise ValueError("Only raster primitives accept rows")
        elif self.type == "curve" and n != 3:
            raise ValueError("Quadratic curves take three points")
        elif self.type in ("ellipse", "rectangle"):
            if n != 2 or any(a > b for a, b in zip(*self.points)):
                raise ValueError("Invalid bounds")
        elif n < {"polygon": 3, "line": 2, "curve": 3}.get(self.type, 1):
            raise ValueError("Missing points")
        return self


class Bone(Model):
    id: Id
    parent: Id | None = None
    position: Point
    pivot: Point = (0, 0)
    rotation: N = 0
    scale: tuple[
        Annotated[float, Field(gt=0, le=8)], Annotated[float, Field(gt=0, le=8)]
    ] = (1, 1)
    z: int = Field(default=0, ge=-128, le=128)
    visible: bool = True
    geometry: list[Shape] = Field(max_length=64)
    views: dict[Direction, list[Shape]] = Field(default_factory=dict)


class Character(Model):
    version: Literal[1]
    name: str = Field(min_length=1, max_length=80)
    canvas: tuple[
        Annotated[int, Field(ge=16, le=256)], Annotated[int, Field(ge=16, le=256)]
    ]
    palette: dict[Annotated[str, Field(pattern=r"^[a-zA-Z0-9]$")], Color] = Field(
        min_length=1, max_length=48
    )
    bones: list[Bone] = Field(min_length=1, max_length=80)

    @model_validator(mode="after")
    def hierarchy(self):
        seen = set()
        total = 0
        pixels = 0
        for b in self.bones:
            if b.id in seen or (b.parent is not None and b.parent not in seen):
                raise ValueError("Bones need unique ids and parent-first order")
            seen.add(b.id)
            for shapes in [b.geometry, *b.views.values()]:
                points = [pt for shape in shapes for pt in shape.points]
                if points:
                    x, y = zip(*points)
                    pixels += (max(x) - min(x) + 96) * (max(y) - min(y) + 96)
            if pixels > 4_000_000:
                raise ValueError("Raster layer area budget exceeded")
            for s in b.geometry + [s for view in b.views.values() for s in view]:
                total += 1 + sum(map(len, s.rows)) // 32
                if s.rows:
                    if set("".join(s.rows)) - set(self.palette) - {"."}:
                        raise ValueError("Unknown raster color")
                elif s.color not in self.palette:
                    raise ValueError("Unknown geometry color")
        if total > 3500:
            raise ValueError("Geometry budget exceeded")
        return self


class Key(Model):
    t: Annotated[float, Field(ge=0, le=1)]
    angle: N = 0
    dx: N = 0
    dy: N = 0
    visible: bool = True
    z: int = Field(default=0, ge=-128, le=128)
    view: Direction | None = None


class Reach(Model):
    upper: Id
    lower: Id
    tip: Id
    bend: Literal[-1, 1] = 1
    # dx/dy key values locate the tip in the upper joint parent's coordinate system.
    targets: list[Key] = Field(min_length=1, max_length=64)


class Motion(Model):
    version: Literal[1] = 1
    name: str = Field(min_length=1, max_length=80)
    tracks: dict[Id, Annotated[list[Key], Field(min_length=1, max_length=64)]] = Field(
        max_length=80
    )
    reaches: list[Reach] = Field(default_factory=list, max_length=8)
    interpolation: Literal["linear", "step"] = "linear"

    @model_validator(mode="after")
    def ordered(self):
        for keys in [*self.tracks.values(), *(r.targets for r in self.reaches)]:
            if any(b.t <= a.t for a, b in zip(keys, keys[1:])):
                raise ValueError("Key times must increase")
        return self


def pose(keys, t, mode):
    prev = keys[0]
    for k in keys[1:]:
        if t < k.t:
            u = 0 if mode == "step" else max(0, (t - prev.t) / (k.t - prev.t))
            return prev.model_copy(
                update={
                    v: getattr(prev, v) * (1 - u) + getattr(k, v) * u
                    for v in ("angle", "dx", "dy")
                }
            )
        prev = k
    return prev


def translate(x, y):
    return np.array([[1.0, 0, x], [0, 1.0, y], [0, 0, 1.0]])


def draw_shapes(shapes, palette):
    # Local origin offsets leave room for signed geometry.
    coords = [p for s in shapes for p in s.points]
    if not coords:
        return None
    x = min(round(p[0]) for p in coords)
    y = min(round(p[1]) for p in coords)
    w = (
        max(
            round(p[0]) + (len(s.rows[0]) if s.rows else 1)
            for s in shapes
            for p in s.points
        )
        - x
    )
    h = (
        max(
            round(p[1]) + (len(s.rows) if s.rows else 1)
            for s in shapes
            for p in s.points
        )
        - y
    )
    im = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(im)
    for s in shapes:
        pts = [(round(a) - x, round(b) - y) for a, b in s.points]
        if s.rows:
            for j, row in enumerate(s.rows):
                for i, c in enumerate(row):
                    if c != ".":
                        d.point(
                            (pts[0][0] + i, pts[0][1] + j),
                            fill=(0, 0, 0, 0) if s.type == "mask" else palette[c],
                        )
        elif s.type == "curve":
            a, b, c = np.array(pts[:3])
            d.line(
                [
                    tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c)
                    for t in np.linspace(0, 1, 24)
                ],
                fill=palette[s.color],
            )
        else:
            method = "point" if s.type in ("pixel", "cluster") else s.type
            getattr(d, method)(pts, fill=palette[s.color])
    return im, translate(x, y)


class Renderer:
    def __init__(self, character):
        self.c = character
        self.joints = {b.id: b for b in character.bones}
        self.layers = {
            (b.id, v): draw_shapes(shapes, character.palette)
            for b in character.bones
            for v, shapes in {None: b.geometry, **b.views}.items()
        }

    def reach_angles(self, motion, t, poses, intensity):
        angles = {}
        for reach in motion.reaches:
            ids = (reach.upper, reach.lower, reach.tip)
            if any(id not in self.joints for id in ids):
                raise ValueError("Unknown IK joint")
            upper, lower, tip = [self.joints[id] for id in ids]
            if (
                lower.parent != upper.id
                or tip.parent != lower.id
                or upper.scale != (1, 1)
                or lower.scale != (1, 1)
            ):
                raise ValueError(
                    "A reach needs two connected unit-scale segments and a tip"
                )

            def offset(b):
                key = poses[b.id]
                return np.array(b.position) + np.array([key.dx, key.dy]) * intensity

            a = offset(lower) - upper.pivot
            b = offset(tip) - lower.pivot
            target = pose(reach.targets, t, motion.interpolation)
            dx, dy = np.array([target.dx, target.dy]) - offset(upper)
            l1, l2 = hypot(*a), hypot(*b)
            if min(l1, l2) < 0.001:
                raise ValueError("IK segments need nonzero lengths")
            elbow = reach.bend * acos(
                np.clip((dx * dx + dy * dy - l1 * l1 - l2 * l2) / (2 * l1 * l2), -1, 1)
            )
            first = atan2(dy, dx) - atan2(l2 * sin(elbow), l1 + l2 * cos(elbow))
            angles[upper.id] = first - atan2(a[1], a[0])
            angles[lower.id] = elbow + atan2(a[1], a[0]) - atan2(b[1], b[0])
        return angles

    def frame(self, motion=None, t=0, direction="Front", size=None, intensity=1):
        c = self.c
        if motion and set(motion.tracks) - {b.id for b in c.bones}:
            raise ValueError("Unknown joint")
        worlds = {}
        layers = []
        out = Image.new("RGBA", c.canvas)
        rest = Key(t=0)
        poses = {
            b.id: pose(motion.tracks[b.id], t, motion.interpolation)
            if motion and b.id in motion.tracks
            else rest
            for b in c.bones
        }
        reaches = (
            self.reach_angles(motion, t, poses, intensity)
            if motion and motion.reaches
            else {}
        )
        for b in c.bones:
            k = poses[b.id]
            r = reaches.get(b.id, radians(b.rotation + k.angle * intensity))
            mat = (
                translate(
                    b.position[0] + k.dx * intensity, b.position[1] + k.dy * intensity
                )
                @ np.array(
                    [
                        [cos(r) * b.scale[0], -sin(r) * b.scale[1], 0],
                        [sin(r) * b.scale[0], cos(r) * b.scale[1], 0],
                        [0, 0, 1],
                    ]
                )
                @ translate(-b.pivot[0], -b.pivot[1])
            )
            worlds[b.id] = worlds.get(b.parent, np.eye(3)) @ mat
            layer = self.layers.get(
                (b.id, k.view or direction), self.layers[b.id, None]
            )
            if b.visible and k.visible and layer:
                im, origin = layer
                inv = np.linalg.inv(worlds[b.id] @ origin)[:2].flatten()
                layers.append((b.z + k.z, im, inv))
        for _, im, inv in sorted(layers, key=lambda l: l[0]):
            out.alpha_composite(
                im.transform(
                    c.canvas, Image.Transform.AFFINE, inv, Image.Resampling.NEAREST
                )
            )
        if size and tuple(size) != c.canvas:
            out = ImageOps.contain(out, tuple(size), Image.Resampling.NEAREST)
            canvas = Image.new("RGBA", tuple(size))
            canvas.alpha_composite(
                out, ((size[0] - out.width) // 2, size[1] - out.height)
            )
            out = canvas
        return out
