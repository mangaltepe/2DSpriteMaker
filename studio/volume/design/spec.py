"""Persistent source for generated characters, independent of the legacy costume catalog."""

from typing import Annotated, Literal
import os
import numpy as np
from pydantic import Field, model_validator
from .geometry import Angle, Solid, Transform, Vec, tessellate, surface_frame
from ..spec import Spec, Tone, Finish, Layer, Profile, Unit
from ..rig import joints

Name = Annotated[str, Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,47}$")]
Description = Annotated[str, Field(min_length=1, max_length=400)]


class GarmentCut(Spec):
    hem_flare: float = Field(default=1, ge=0.7, le=1.6)
    collar_rise: float = Field(default=1, ge=0.6, le=1.8)
    cuff_width: float = Field(default=1, ge=0.7, le=1.7)
    fasteners: int = Field(default=3, ge=0, le=5)


class Blueprint(Spec):
    brief: Description
    silhouette: Description
    personality: Description
    signature: Description
    palette: list[Tone] = Field(min_length=2, max_length=8)
    age: str = Field(default="adult", max_length=100)
    style: str = Field(default="Illustrated adventure", max_length=120)
    target: int = Field(default=96, ge=16, le=256)
    cut: GarmentCut | None = None


class Pattern(Spec):
    """A repeated binary pigment mask in bind-space cm, with a fixed native LOD."""

    tile: list[Annotated[str, Field(pattern=r"^[01]{1,16}$")]] = Field(
        min_length=1, max_length=16
    )
    pitch: float = Field(default=3, ge=0.5, le=40)
    angle: float = Field(default=0, ge=-180, le=180)
    axes: Literal["xy", "xz", "zy"] = "xy"
    contrast: int = Field(default=1, ge=-3, le=3)
    minimum_pixels: int = Field(default=64, ge=16, le=256)

    @model_validator(mode="after")
    def rectangular(self):
        if len({len(row) for row in self.tile}) != 1:
            raise ValueError("Pattern rows need equal width")
        return self


class SurfaceDetail(Spec):
    """Procedural bind-space shading layer, independent of asset category."""
    kind: Literal["stripes", "crosshatch", "cells", "grain", "cracks", "gradient"]
    pitch: float = Field(default=4, ge=0.5, le=40)
    angle: float = Field(default=0, ge=-180, le=180)
    axes: Literal["xy", "xz", "zy"] = "xy"
    strength: float = Field(default=1, ge=-3, le=3)
    width: float = Field(default=0.2, ge=0.05, le=0.5)
    minimum_pixels: int = Field(default=64, ge=16, le=256)
    seed: int = Field(default=0, ge=0, le=65535)


class Pigment(Finish):
    color: Tone
    ramp: Annotated[list[Tone], Field(min_length=2, max_length=8)] | None = None
    pattern: Pattern | None = None
    details: list[SurfaceDetail] = Field(default_factory=list, max_length=6)
    metallic: Unit = 0
    fresnel: Unit = 0
    wrap_light: Unit = 0


class Driver(Spec):
    source: Name
    read_axis: Literal["x", "y", "z"] = "z"
    axis: Literal["x", "y", "z"] = "z"
    gain: float = Field(default=0.5, ge=-2, le=2)
    limit: float = Field(default=30, ge=0, le=120)


class SecondaryMotion(Spec):
    source: Name
    axis: Literal["x","y","z"] = "z"
    drive_axis: Literal["x","y","z"] = "x"
    gain: float = Field(default=0.4, ge=-3, le=3)
    frequency: float = Field(default=3, ge=0.5, le=12)
    damping: float = Field(default=0.65, ge=0.15, le=2)
    limit: float = Field(default=25, ge=0, le=75)


class Node(Spec):
    id: Name
    parent: Name | None = None
    offset: Vec
    rotate: tuple[Angle, Angle, Angle] = (0, 0, 0)
    driver: Driver | None = None
    secondary: SecondaryMotion | None = None


class Socket(Spec):
    joint: Name
    offset: Vec = (0, 0, 0)


class SurfaceAnchor(Spec):
    face: int = Field(ge=0, le=12000)
    weights: tuple[Unit, Unit, Unit] = (1 / 3, 1 / 3, 1 / 3)

    @model_validator(mode="after")
    def normalized(self):
        if abs(sum(self.weights) - 1) > 1e-6:
            raise ValueError("Surface weights must sum to one")
        return self


class SkinBand(Spec):
    joint: Name
    axis: Literal["x", "y", "z"] = "y"
    start: float = Field(ge=-250, le=250)
    end: float = Field(ge=-250, le=250)
    influence: Unit = 1

    @model_validator(mode="after")
    def span(self):
        if abs(self.end - self.start) < 0.01:
            raise ValueError("Skin transition needs a nonzero interval")
        return self


class Component(Spec):
    id: Name
    parent: Name | None = None
    attachment: Name | None = None
    layer: Layer
    anchor: SurfaceAnchor | None = None
    skin: SkinBand | None = None
    geometry: Solid
    transform: Transform = Field(default_factory=Transform)
    material: Name
    visible: bool = True
    locked: bool = False
    smooth: bool = True
    minimum_pixels: int = Field(default=16, ge=16, le=256)
    deformation: Literal["rigid", "organic"] = "rigid"


def limit(name, default):
    return max(1, min(default, int(os.getenv("SPRITE_DESIGN_" + name, str(default)))))


class DesignDNA(Spec):
    version: Literal["character-dna/2"] = "character-dna/2"
    name: str = Field(min_length=1, max_length=80)
    seed: int = Field(ge=0, le=2**31 - 1)
    blueprint: Blueprint
    height: float = Field(default=1, ge=0.78, le=1.12)
    breadth: float = Field(default=1, ge=0.7, le=1.3)
    arm_length: float = Field(default=1, ge=0.8, le=1.24)
    leg_length: float = Field(default=1, ge=0.9, le=1.11)
    profile: Profile = "Stylized RPG"
    rig_type: Literal["humanoid", "static"] = "humanoid"
    roles: dict[Name, Name] = Field(default_factory=dict, max_length=16)
    joints: list[Node] = Field(default_factory=list, max_length=40)
    sockets: dict[Name, Socket] = Field(default_factory=dict, max_length=40)
    movement: Literal["Heavy", "Agile", "Tired", "Confident", "Alert"] = "Confident"
    materials: dict[Name, Pigment] = Field(min_length=1, max_length=32)
    components: list[Component] = Field(min_length=1, max_length=120)
    light_yaw: float = Field(default=-38, ge=-180, le=180)
    rim: Unit = 0.32
    outline: Unit = 0.76

    @property
    def colors(self):
        return {k: v.color for k, v in self.materials.items()}

    @property
    def finishes(self):
        return self.materials

    @property
    def hidden(self):
        return ()

    @property
    def build(self):
        return "generated"

    @property
    def weapon(self):
        return "generated"

    @property
    def tip(self):
        return self.sockets.get("weapon_tip", Socket(joint="Rhand")).offset

    def hierarchy(self):
        rig = joints(self) if self.rig_type == "humanoid" else {}
        if self.rig_type == "humanoid":
            rig["root"] = (None, (0, 84 + 77 * (self.leg_length - 1), 0))
            for child, (parent, offset) in list(rig.items()):
                factor = self.length_factor(parent)
                if factor != 1:
                    rig[child] = (parent, (offset[0], offset[1] * factor, offset[2]))
            rig.update(
                chest=("spine", (0, 24, 0)),
                neck=("chest", (0, 26, 0)),
                capeTip=("cloak", (0, -32, -2)),
            )
            for side, sign in (("L", -1), ("R", 1)):
                rig[side + "toe"] = (side + "foot", (0, -6, 13))
                rig[side + "clavicle"] = ("chest", (sign * 8, 16, 0))
        reserved = set(rig)
        if (
            not set(self.roles) <= set(rig)
            or len(set(self.roles.values())) != len(self.roles)
            or set(self.roles.values()) & reserved
        ):
            raise ValueError(
                "Role bindings require unique authored aliases for humanoid roles"
            )
        reserved.update(self.roles.values())
        for j in self.joints:
            parent = self.role(j.parent)
            if (
                j.id in reserved
                or j.id in rig
                or (parent is not None and parent not in rig)
            ):
                raise ValueError(
                    "Joint IDs must be unique and parents precede children"
                )
            if j.parent is None and rig:
                raise ValueError("Only one skeleton root is supported")
            if j.driver and self.role(j.driver.source) not in rig:
                raise ValueError("Drivers must reference an existing joint")
            if j.secondary and self.role(j.secondary.source) not in rig:
                raise ValueError("Secondary motion source must precede its joint")
            rig[j.id] = (parent, j.offset)
        if not rig:
            raise ValueError("Define a root for a static skeleton")
        if len(rig) > 64:
            raise ValueError("Design exceeds joint budget")
        return rig

    def role(self, name):
        return next((role for role, alias in self.roles.items() if alias == name), name)

    def length_factor(self, joint):
        if joint in ("Larm", "Rarm", "Lelbow", "Relbow"):
            return self.arm_length
        if joint in ("Lhip", "Rhip", "Lknee", "Rknee"):
            return self.leg_length
        return 1

    def extend_pose(self, world, rig, secondary_angles=None):
        from ..rig import quaternion_matrix, orientation

        for joint in self.joints:
            local = np.eye(4)
            local[:3, 3] = joint.offset
            angles = list(joint.rotate)
            driver = joint.driver
            if driver:
                source = self.role(driver.source)
                parent = rig[source][0]
                rot = world[source][:3, :3]
                if parent:
                    rot = world[parent][:3, :3].T @ rot
                axis = "xyz".index(driver.read_axis)
                j, k = (axis + 1) % 3, (axis + 2) % 3
                turn = np.degrees(
                    np.arctan2(rot[k, j] - rot[j, k], rot[j, j] + rot[k, k])
                )
                angles["xyz".index(driver.axis)] += np.clip(
                    turn * driver.gain, -driver.limit, driver.limit
                )
            if joint.secondary and secondary_angles:
                angles["xyz".index(joint.secondary.axis)] += secondary_angles.get(joint.id,0.0)
            local[:3, :3] = quaternion_matrix(orientation(*angles))
            world[joint.id] = (
                world[self.role(joint.parent)] @ local if joint.parent else local
            )
        return world

    def meshes(self):
        from ..model import Mesh

        rig = self.hierarchy()
        for name, s in self.sockets.items():
            if (
                self.role(s.joint) not in rig
                or name in rig
                or name in self.roles.values()
            ):
                raise ValueError("Invalid joint socket")
        if (
            self.rig_type == "humanoid"
            and "weapon_tip" in self.sockets
            and self.role(self.sockets["weapon_tip"].joint) != "Rhand"
        ):
            raise ValueError("Organic weapon trajectories need a right-hand weapon_tip")
        states = {}
        meshes = []
        triangles = vertices = 0
        for c in self.components:
            if c.id in states or (c.parent and c.parent not in states):
                raise ValueError(
                    "Component parents must precede children and IDs must be unique"
                )
            if c.skin and (self.role(c.skin.joint) not in rig or c.anchor):
                raise ValueError(
                    "Skin band needs a valid secondary joint and no surface anchor"
                )
            if c.material not in self.materials:
                raise ValueError("Unknown component material")
            parent = states.get(c.parent)
            visible = c.visible and (not parent or parent[2])
            lod = max(c.minimum_pixels, parent[3] if parent else 16)
            if c.anchor:
                if not parent or c.attachment or c.anchor.face >= len(parent[5]):
                    raise ValueError(
                        "A surface attachment needs a valid parent triangle and inherits its joint"
                    )
                joint = parent[0]
                start = np.eye(4)
                start[:3, 3], start[:3, :3] = surface_frame(
                    parent[4][parent[5][c.anchor.face]], c.anchor.weights
                )
            elif c.attachment:
                socket = self.sockets.get(c.attachment)
                joint = self.role(socket.joint if socket else c.attachment)
                start = np.eye(4)
                if socket:
                    start[:3, 3] = socket.offset
            elif parent:
                joint, start = parent[:2]
            else:
                raise ValueError("A root component needs an attachment")
            if joint not in rig:
                raise ValueError("Unknown attachment")
            m = start @ c.transform.matrix()
            v, f = tessellate(c.geometry)
            v = v @ m[:3, :3].T + m[:3, 3]
            areas = np.linalg.norm(
                np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]), axis=1
            )
            if (
                abs(v).max() > 300
                or areas.min() < 1e-9
                or np.linalg.cond(m[:3, :3]) > 1e5
            ):
                raise ValueError("Component transform exceeds design bounds")
            triangles += len(f)
            vertices += len(v)
            if triangles > limit("TRIANGLES", 12000) or vertices > limit(
                "VERTICES", 10000
            ):
                raise ValueError("Character mesh budget exceeded")
            states[c.id] = (joint, m, visible, lod, v, f)
            if visible:
                meshes.append(
                    Mesh(
                        joint,
                        c.layer,
                        c.material,
                        v * [1, self.length_factor(joint), 1],
                        f,
                        c.smooth,
                        c.id,
                        lod,
                        c.deformation == "organic" and not c.anchor and not c.skin,
                        (c.parent, c.anchor.face, c.anchor.weights)
                        if c.anchor
                        else None,
                        c.skin,
                    )
                )
        return meshes

    @model_validator(mode="after")
    def valid(self):
        if not self.meshes():
            raise ValueError("A design needs visible geometry")
        return self
