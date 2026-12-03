"""Local concept sheets and editable procedural artwork for the offline studio."""

from hashlib import sha256
from math import sin, cos, pi
from .spec import (
    Blueprint,
    Component,
    DesignDNA,
    GarmentCut,
    Pigment,
    Socket,
    Node,
    Name,
)
import numpy as np
from ..spec import Spec
from pydantic import Field
from typing import Literal


class Draft(Spec):
    name: str = Field(min_length=1, max_length=80)
    blueprint: Blueprint
    height: float = Field(default=1, ge=0.78, le=1.12)
    breadth: float = Field(default=1, ge=0.7, le=1.3)
    scaffold: bool = True
    arm_length: float = Field(default=1, ge=0.8, le=1.24)
    leg_length: float = Field(default=1, ge=0.9, le=1.11)
    face_width: float = Field(default=1, ge=0.65, le=1.45)
    stoop: float = Field(default=0, ge=-5, le=14)
    rig_type: Literal["humanoid", "static"] = "humanoid"
    roles: dict[Name, Name] = Field(default_factory=dict, max_length=16)
    joints: list[Node] = Field(default_factory=list, max_length=16)
    sockets: dict[Name, Socket] = Field(default_factory=dict, max_length=16)
    materials: dict[Name, Pigment] = Field(default_factory=dict, max_length=12)
    silhouette: list[Component] = Field(min_length=1, max_length=10)
    movement: Literal["Heavy", "Agile", "Tired", "Confident", "Alert"] = "Confident"


class Five(Spec):
    concepts: list[Draft] = Field(min_length=5, max_length=5)


def component(
    key,
    layer,
    attachment,
    material,
    geometry,
    *,
    pos=(0, 0, 0),
    rotation=(0, 0, 0),
    parent=None,
    organic=False,
    lod=16,
    smooth=True,
):
    return Component(
        id=key,
        layer=layer,
        attachment=attachment,
        parent=parent,
        material=material,
        geometry=geometry,
        transform=dict(translate=pos, rotate=rotation),
        smooth=smooth,
        minimum_pixels=lod,
        deformation="organic" if organic else "rigid",
    )


def loft(rings, n=12):
    return dict(
        op="loft", sides=n, rings=[tuple(r) + (0,) * (6 - len(r)) for r in rings]
    )


def plate(points, depth=2, bevel=0.12):
    return dict(op="extrude", profile=points, depth=depth, bevel=bevel)


def strand(path, r1, r2):
    return dict(op="bezier", path=path, radii=(r1, r2))


def colors(bp):
    tones = bp.palette
    return {
        k: Pigment(color=v, roughness=r, specular=s)
        for k, v, r, s in (
            ("textile", tones[0], 0.9, 0.12),
            ("hem", tones[1], 0.7, 0.17),
            ("enamel", tones[-1], 0.35, 0.5),
            ("brass", "#e0af69", 0.36, 0.55),
            ("skin", "#bc826a", 0.72, 0.18),
            ("mane", "#342d40", 0.88, 0.1),
            ("sole", "#493742", 0.78, 0.15),
            ("glint", "#eaddbc", 0.47, 0.25),
            ("pupil", "#302b3c", 0.75, 0.08),
        )
    }


STYLE_CUTS = {
    "Cinematic": GarmentCut(),
    "Dark fantasy": GarmentCut(
        hem_flare=1.22, collar_rise=1.55, cuff_width=1.24, fasteners=4
    ),
    "Stylized RPG": GarmentCut(hem_flare=1.14, collar_rise=1.18, cuff_width=1.4),
    "Retro": GarmentCut(hem_flare=1.06, collar_rise=0.82, cuff_width=1.5, fasteners=1),
    "Minimalist": GarmentCut(
        hem_flare=0.82, collar_rise=0.68, cuff_width=0.82, fasteners=0
    ),
    "High detail": GarmentCut(
        hem_flare=1.09, collar_rise=1.3, cuff_width=1.08, fasteners=5
    ),
}


def anatomy(d, cut):
    b = d.breadth
    f = d.face_width
    z = d.stoop
    rows = []

    def add(*args, **kw):
        rows.append(component(*args, **kw))

    add(
        "bodice",
        "anatomy",
        "spine",
        "textile",
        loft(
            [
                (-6, 12 * b, 8),
                (7, 15 * b, 11),
                (22, 13 * b, 9, 0, z * 0.22),
                (37, 21 * b, 11, 0, z * 0.6),
                (45, 17 * b, 8, 0, z * 0.78),
                (49, 6, 6, 0, z),
            ]
        ),
        organic=True,
    )
    add(
        "pelvis-shell",
        "anatomy",
        "root",
        "textile",
        loft([(-10, 11 * b, 8), (-3, 16 * b, 11), (6, 14 * b, 9)]),
        organic=True,
    )
    add(
        "jaw",
        "face",
        "head",
        "skin",
        loft(
            [
                (-4, 3.6 * f, 4, 0, 2),
                (0, 7.8 * f, 7, 0, 2),
                (6, 10 * f, 9),
                (15, 10.6 * f, 9),
                (21, 8 * f, 7),
                (23, 3 * f, 4),
            ]
        ),
        pos=(0, 0, z),
    )
    add(
        "hairline",
        "hair",
        None,
        "mane",
        loft(
            [
                (12, 10.6 * f, 8.8, 0, -0.7),
                (19, 11 * f, 9),
                (24, 8.4 * f, 7),
                (25, 4, 4),
            ]
        ),
        parent="jaw",
    )
    for side, sign in (("L", -1), ("R", 1)):

        def limb(key, joint, mat, rings):
            add(side + key, "anatomy", side + joint, mat, loft(rings, 10), organic=True)

        limb(
            "sleeve",
            "arm",
            "textile",
            [
                (-26, 4 * cut.cuff_width, 4 * cut.cuff_width, sign * 4, 1),
                (-19, 5, 5, sign * 3),
                (-6, 7.7 * b, 7, sign),
                (1, 6.3 * b, 6),
            ],
        )
        limb(
            "bracer",
            "elbow",
            "hem",
            [(-21, 3.2, 3.4, sign * 3, 4), (-10, 5.3, 5, sign * 1.4, 2), (1, 4.8, 4.7)],
        )
        limb(
            "palm",
            "hand",
            "skin",
            [(-9, 2.1, 2.3, sign * 2, 2), (-5, 4, 3.6, sign), (1, 3, 3)],
        )
        limb(
            "thigh",
            "hip",
            "textile",
            [(-39, 4, 5, sign * 2), (-23, 6, 6.5, sign), (-5, 8.3 * b, 8), (1, 7, 6)],
        )
        limb(
            "boot",
            "knee",
            "sole",
            [(-37, 4.1, 5, sign * 2), (-20, 5.8, 6), (-7, 5.2, 5.8), (0, 4.5, 5)],
        )
        limb(
            "shoe",
            "foot",
            "sole",
            [(-5, 5.5, 10.5, 0, 3), (-2, 6, 11, 0, 4), (2, 4.5, 6.5)],
        )
    return rows


THEMES = [
    (
        "Lumen Moth",
        "winged lantern cartographer",
        "swept split wings and a luminous hood",
        "velvet and moonstone",
        ["#374263", "#a95768", "#bfe7c3"],
        1.02,
        0.83,
        0.86,
        1,
    ),
    (
        "Kiln Cantor",
        "bronze bell keeper",
        "tiered bell mantle and broad furnace crown",
        "bronze enamel",
        ["#30545c", "#ba6845", "#f4bf77"],
        0.93,
        1.26,
        1.16,
        4,
    ),
    (
        "Reed Pilot",
        "marsh navigator",
        "wide reed brim and leaning feather mast",
        "patinated verdigris",
        ["#53465a", "#52877d", "#edb567"],
        1.05,
        0.8,
        0.9,
        0,
    ),
    (
        "Meridian Reader",
        "elder observatory scholar",
        "offset orbital halo and long split coat",
        "indigo and porcelain",
        ["#393759", "#7f6487", "#e2d29a"],
        0.96,
        0.93,
        1.1,
        8,
    ),
    (
        "Coral Herald",
        "reef messenger",
        "branching coral crown and asymmetric shoulder fan",
        "lacquered sea glass",
        ["#315966", "#91445c", "#ffb09b"],
        0.99,
        1.08,
        0.91,
        2,
    ),
]


def signature(i):
    rows = []

    def add(key, joint, mat, g, **kw):
        rows.append(component(key, "ornament", joint, mat, g, **kw))

    if i == 0:
        for side, s in (("west", -1), ("east", 1)):
            p = [
                (s * x, y)
                for x, y in [(6, 5), (38, 39), (47, 42), (42, 17), (21, -5), (8, -10)]
            ]
            add(side + "-sail", "spine", "hem", plate(p, 3), pos=(0, 19, -11))
            add(
                side + "-tail",
                "spine",
                "textile",
                plate(
                    [
                        (s * x, y)
                        for x, y in [(6, 16), (28, 9), (35, -21), (28, -35), (12, -17)]
                    ],
                    2.5,
                ),
                pos=(0, 14, -10),
            )
        add(
            "hood",
            "head",
            "textile",
            loft(
                [(13, 12, 10), (20, 11, 10), (29, 7, 6, -3, -1), (35, 1.5, 2, -7, -2)],
                10,
            ),
        )
    elif i == 1:
        add(
            "bell-yoke",
            "spine",
            "enamel",
            loft(
                [(29, 28, 14), (32, 30, 15), (35, 26, 13), (42, 19, 11), (48, 12, 8)],
                12,
            ),
        )
        add(
            "kiln-crown",
            "head",
            "hem",
            loft([(14, 13, 11), (17, 14, 12), (27, 11, 9), (33, 6, 6), (35, 4, 4)], 8),
        )
    elif i == 2:
        add(
            "reed-brim",
            "head",
            "hem",
            loft(
                [
                    (13, 26, 18),
                    (15, 28, 19),
                    (18, 19, 14),
                    (20, 12, 10),
                    (28, 4, 4, -4),
                ],
                16,
            ),
            rotation=(3, 0, -9),
        )
        add(
            "sail-plume",
            "head",
            "enamel",
            strand([(1, 21, -2), (6, 38, -4), (20, 51, -9), (28, 49, -12)], 4.3, 0.5),
        )
    elif i == 3:
        for j in range(4):
            a, b = j * pi / 2, (j + 1) * pi / 2

            def at(t):
                return (23 * cos(t), 17 + 23 * sin(t), -9)

            p0 = np.array(at(a))
            p3 = np.array(at(b))
            k = 23 * 0.552285
            add(
                "meridian-" + str(j),
                "head",
                "brass",
                strand(
                    [
                        p0,
                        p0 + k * np.array([-sin(a), cos(a), 0]),
                        p3 - k * np.array([-sin(b), cos(b), 0]),
                        p3,
                    ],
                    1.6,
                    1.6,
                ),
            )
        add(
            "cowl",
            "head",
            "hem",
            loft([(12, 12, 10), (18, 13, 11), (24, 8, 7, -3)], 10),
        )
    else:
        for s in (-1, 1):
            add(
                "coral-" + str(s + 1),
                "head",
                "enamel",
                strand(
                    [
                        (s * 6, 16, -2),
                        (s * 21, 23, -4),
                        (s * 12, 35, -8),
                        (s * 24, 43, -6),
                    ],
                    3.5,
                    1,
                ),
            )
            add(
                "spur-" + str(s + 1),
                "head",
                "enamel",
                strand(
                    [
                        (s * 14, 26, -6),
                        (s * 25, 25, -5),
                        (s * 25, 33, -4),
                        (s * 30, 34, -3),
                    ],
                    2.8,
                    0.7,
                ),
            )
        add(
            "gill",
            "Larm",
            "hem",
            plate([(-2, 5), (-18, 16), (-24, 9), (-21, -10), (-10, -17)], 4),
        )
    return rows


def local_draft(i, target, profile):
    name, role, silhouette, style, pal, h, b, f, z = THEMES[i]
    bp = Blueprint(
        brief=role,
        silhouette=silhouette,
        signature=style,
        personality=["watchful", "solemn", "quick", "thoughtful", "bold"][i],
        style=profile,
        target=target,
        palette=pal,
    )
    if profile in ("Retro", "Minimalist"):
        f *= 1.10
        b *= 1.025
    elif profile == "Dark fantasy":
        b *= 1.03
        z += 2
    skin = ["#d5aba0", "#bc795a", "#c48b64", "#b69883", "#bf9580"][i]
    tones = ["#573f56", "#453d42", "#4b4641", "#cbc7b6", "#483954"]
    materials = {
        "skin": Pigment(color=skin, ramp=["#634951", skin, "#f3c6a0"]),
        "mane": Pigment(color=tones[i]),
    }
    mounts = []
    shapes = signature(i)
    roles = {}
    if i == 0:
        roles = {"spine": "thorax"}
        for j, side in enumerate(("west", "east")):
            mounts.append(
                Node(
                    id=side + "-wing",
                    parent="thorax",
                    offset=(0, 0, 0),
                    driver=dict(
                        source=("Larm", "Rarm")[j],
                        read_axis="x",
                        axis="y",
                        gain=0.42,
                        limit=20,
                    ),
                )
            )
            shapes = [
                c.model_copy(update={"attachment": side + "-wing"})
                if c.id in (side + "-tail", side + "-sail")
                else c
                for c in shapes
            ]
    return Draft(
        name=name,
        roles=roles,
        joints=mounts,
        arm_length=[1.09, 0.91, 1.08, 1.02, 0.92][i],
        leg_length=[1.04, 0.90, 1.06, 0.94, 1.01][i],
        blueprint=bp,
        materials=materials,
        height=h,
        breadth=b,
        face_width=f,
        stoop=z,
        silhouette=shapes,
        movement=["Alert", "Heavy", "Agile", "Tired", "Confident"][i],
    )


def construct(d, seed, profile):
    cut = d.blueprint.cut or STYLE_CUTS[profile]
    return DesignDNA(
        name=d.name,
        seed=seed,
        blueprint=d.blueprint.model_copy(update={"cut": cut}),
        height=d.height,
        breadth=d.breadth,
        arm_length=d.arm_length,
        leg_length=d.leg_length,
        profile=profile,
        rig_type=d.rig_type,
        roles=d.roles,
        joints=d.joints,
        sockets=d.sockets,
        movement=d.movement,
        materials=colors(d.blueprint) | d.materials,
        components=(anatomy(d, cut) if d.scaffold and d.rig_type == "humanoid" else [])
        + d.silhouette,
    )


def seed_for(brief, i, revision):
    return int.from_bytes(
        sha256(f"{brief}/{i}/{revision}".encode()).digest()[:4], "big"
    ) % (2**31)


def local_layers(d, i, stage):
    rows = []
    b = d.breadth
    cut = d.blueprint.cut or STYLE_CUTS[d.profile]

    def add(key, layer, joint, mat, g, **kw):
        rows.append(component(key, layer, joint, mat, g, **kw))

    if stage == "wardrobe":
        length = [24, 16, 14, 44, 21][i]
        add(
            "outer-skirt",
            "clothes",
            "root",
            "hem",
            loft(
                [
                    (-length, (17 * b + i) * cut.hem_flare, 12 + i * 0.6, -i),
                    (-length + 3, (18 * b + i) * cut.hem_flare, 13 + i * 0.6, -i),
                    (-9, 17 * b, 11),
                    (6, 13 * b, 9),
                ],
                14,
            ),
            organic=True,
        )
        add(
            "waist-sash",
            "clothes",
            "root",
            "sole",
            loft([(-3, 15 * b, 10), (0, 16 * b, 11), (5, 15 * b, 10)]),
        )
        add(
            "collar",
            "clothes",
            "spine",
            "hem",
            loft(
                [
                    (33, 18 * b, 11),
                    (38, 19 * b, 12),
                    (44, 14 * b, 11),
                    (44 + (4 + i) * cut.collar_rise, 9, 8),
                ]
            ),
            organic=True,
        )
        for n, s in enumerate((-1, 1)):
            add(
                "coat-panel-" + str(n),
                "clothes",
                "spine",
                "textile",
                plate(
                    [
                        (s * 3, 37),
                        (s * 15 * b, 37),
                        (s * 13 * b, 8),
                        (s * 7, -13 - i * 3),
                        (s * 3, 1),
                    ],
                    2,
                ),
                pos=(0, 0, 10),
                organic=True,
            )
        if i == 0:
            add(
                "night-mantle",
                "cape",
                "cloak",
                "textile",
                loft(
                    [
                        (-76, 17, 3, 3, -5),
                        (-55, 23, 4, 1, -4),
                        (-27, 21, 5, -2, -2),
                        (-5, 13, 4),
                        (0, 7, 3),
                    ],
                    12,
                ),
                organic=True,
            )
            add(
                "wing-brooch",
                "ornament",
                "spine",
                "enamel",
                plate([(-7, 33), (0, 29), (7, 33), (0, 38)], 2),
                pos=(0, 0, 13),
            )
        elif i == 1:
            add(
                "foundry-apron",
                "clothes",
                "root",
                "sole",
                loft(
                    [
                        (-38, 18, 9, 2, 3),
                        (-34, 20, 11, 2, 3),
                        (-6, 17, 12),
                        (5, 15, 11),
                    ],
                    10,
                ),
                organic=True,
            )
            add(
                "apron-band",
                "clothes",
                "root",
                "brass",
                loft([(-36, 19.2, 10.5, 2, 3), (-33, 20.2, 11.3, 2, 3)], 10),
            )
            for side in ("L", "R"):
                add(
                    side + "-hammer-cuff",
                    "armor",
                    side + "elbow",
                    "enamel",
                    loft(
                        [(-20, 4.8, 4.8), (-16, 6.4, 6.2), (-4, 6.7, 6.4), (0, 5.5, 5)],
                        8,
                    ),
                )
            add(
                "cuirass",
                "armor",
                "spine",
                "hem",
                loft(
                    [
                        (5, 15, 11),
                        (11, 17, 12),
                        (29, 24, 14),
                        (35, 24, 13),
                        (39, 18, 11),
                    ],
                    10,
                ),
            )
        elif i == 2:
            for side, sg in (("L", -1), ("R", 1)):
                add(
                    side + "-breeches",
                    "clothes",
                    side + "hip",
                    "hem",
                    loft(
                        [
                            (-34, 5, 5, sg * 2),
                            (-27, 8, 7, sg * 2),
                            (-13, 9, 9),
                            (0, 6, 7),
                        ],
                        10,
                    ),
                    organic=True,
                )
                add(
                    side + "-binding",
                    "clothes",
                    side + "knee",
                    "hem",
                    loft([(-30, 5, 5.3, sg), (-27, 5.2, 5.5, sg)], 10),
                )
            add(
                "dispatch-bag",
                "equipment",
                "root",
                "sole",
                loft(
                    [
                        (-12, 4, 3, -18, 3),
                        (-10, 8, 5, -18, 3),
                        (2, 8, 6, -17, 3),
                        (5, 5, 4, -17, 3),
                    ],
                    8,
                ),
            )
            add(
                "crossbelt",
                "clothes",
                "spine",
                "brass",
                strand([(-16, 0, 9), (-9, 13, 14), (3, 25, 14), (16, 40, 6)], 2.6, 2.2),
                organic=True,
            )
        elif i == 3:
            add(
                "scholar-coat",
                "clothes",
                "root",
                "textile",
                loft(
                    [
                        (-63, 23, 14, 0, -2),
                        (-58, 25, 15, 0, -2),
                        (-29, 19, 13),
                        (-4, 16, 11),
                        (5, 14, 10),
                    ],
                    14,
                ),
                organic=True,
            )
            for j, sg in enumerate((-1, 1)):
                add(
                    "stole-" + str(j),
                    "clothes",
                    "spine",
                    "hem",
                    plate(
                        [
                            (sg * x, y)
                            for x, y in [(3, 40), (12, 41), (11, 8), (8, -45), (4, -52)]
                        ],
                        2,
                    ),
                    pos=(0, 0, 12),
                    organic=True,
                )
                add(
                    "stole-edge-" + str(j),
                    "clothes",
                    None,
                    "brass",
                    strand(
                        [
                            (sg * 5, 36, 2),
                            (sg * 7, 14, 2),
                            (sg * 5, -27, 2),
                            (sg * 4.8, -47, 2),
                        ],
                        0.9,
                        0.85,
                    ),
                    parent="stole-" + str(j),
                    lod=80,
                )
        else:
            add(
                "reef-sash",
                "clothes",
                "root",
                "hem",
                plate([(-15, 7), (-6, 8), (2, -11), (-11, -47), (-20, -39)], 3),
                pos=(0, 0, 10),
                organic=True,
            )
            for j in range(3):
                add(
                    "gill-blade-" + str(j),
                    "armor",
                    "Larm",
                    "enamel",
                    plate([(-3, 3), (-15, 14), (-19, 13), (-12, -5), (-4, -9)], 2),
                    rotation=(0, j * 20, j * 13 - 9),
                    pos=(-j, 1 - j * 2, j * 2),
                )
    if stage == "equipment":
        top = [51, 33, 64, 43, 37][i]
        x = [5, 9, 14, -3, 12][i]
        add(
            "grip",
            "equipment",
            "Rhand",
            "sole",
            strand(
                [(0, -16, 1), (1, 0, 2), (x - 3, top * 0.7, 3), (x, top, 4)], 2.1, 1.6
            ),
        )
        if i in (0, 3):
            add(
                "lamp",
                "equipment",
                "Rhand",
                "brass",
                loft(
                    [
                        (top - 2, 3, 3, x, 4),
                        (top + 3, 8, 6, x, 4),
                        (top + 15, 5, 4, x, 4),
                        (top + 18, 2, 2, x, 4),
                    ],
                    6,
                ),
            )
            add(
                "lamp-pane",
                "equipment",
                "Rhand",
                "enamel",
                loft(
                    [
                        (top + 2, 4, 4, x, 5),
                        (top + 6, 7.5, 5.9, x, 5),
                        (top + 13, 4, 3.6, x, 5),
                    ],
                    6,
                ),
            )
        elif i == 1:
            add(
                "handbell",
                "equipment",
                "Rhand",
                "brass",
                loft(
                    [
                        (top - 10, 14, 11, x, 3),
                        (top - 7, 14.7, 11.7, x, 3),
                        (top, 7.5, 7, x, 3),
                        (top + 5, 4, 4, x, 3),
                    ],
                    12,
                ),
            )
        else:
            add(
                "crook",
                "equipment",
                "Rhand",
                "enamel",
                strand(
                    [
                        (x, top - 3, 4),
                        (x + 9, top + 13, 4),
                        (x + 17, top + 10, 4),
                        (x + 13, top + 1, 4),
                    ],
                    3,
                    1.2,
                ),
            )
    if stage == "features":
        for n, s in enumerate((-1, 1)):
            add(
                "eye-" + str(n),
                "face",
                None,
                "pupil",
                plate([(-2, 0), (1.8, -0.3), (2.1, 1.7), (-1, 2.1)], 1),
                parent="jaw",
                pos=(s * 4, 8, 8.7),
            )
            add(
                "brow-" + str(n),
                "face",
                None,
                "mane",
                strand(
                    [
                        (s * 1.8, 12, 8),
                        (s * 3.5, 13, 9),
                        (s * 6, 12.7, 8),
                        (s * 8, 11.7, 6),
                    ],
                    1.2,
                    0.7,
                ),
                parent="jaw",
            )
            add(
                "tress-" + str(n),
                "hair",
                None,
                "mane",
                strand(
                    [
                        (s * 8, 17, 2),
                        (s * 12, 10, 2),
                        (s * 9, 1, -3),
                        (s * (11 + i), -5 - i * 2, -3),
                    ],
                    3.8,
                    1,
                ),
                parent="jaw",
                organic=True,
            )
        add(
            "nose",
            "face",
            None,
            "skin",
            loft([(4, 1.7, 2, 0, 9), (6, 2.4, 2.4, 0, 10), (11, 1.4, 0.9, 0, 8)], 6),
            parent="jaw",
        )
        if i == 0:
            for n, sg in enumerate((-1, 1)):
                add(
                    "mask-" + str(n),
                    "face",
                    None,
                    "enamel",
                    plate(
                        [
                            (sg * x, y)
                            for x, y in [(1, 9), (4, 6), (9, 8), (10, 13), (4, 12)]
                        ],
                        1.5,
                    ),
                    parent="jaw",
                    pos=(0, 0, 9.1),
                )
                add(
                    "mask-eye-" + str(n),
                    "face",
                    None,
                    "pupil",
                    plate([(-1.7, 0), (1.6, -0.2), (2, 1.5), (-1, 1.4)], 1),
                    parent="jaw",
                    pos=(sg * 5, 9, 11),
                )
        elif i == 1:
            add(
                "beard-guard",
                "face",
                None,
                "brass",
                loft([(-6, 4, 3, 0, 3), (-2, 9, 6, 0, 3), (3, 9.5, 6.4, 0, 3)], 8),
                parent="jaw",
            )
        elif i == 3:
            for n, (x, length) in enumerate([(-5, 13), (0, 22), (5, 15)]):
                add(
                    "silver-lock-" + str(n),
                    "hair",
                    None,
                    "glint",
                    strand(
                        [
                            (x, 3, 9),
                            (x * 1.5, -2, 13),
                            (x * 0.7, -length * 0.6, 14),
                            (x + 2, -length, 11),
                        ],
                        3.8,
                        0.6,
                    ),
                    parent="jaw",
                    organic=True,
                )
        elif i == 4:
            for n, sg in enumerate((-1, 1)):
                add(
                    "ear-fin-" + str(n),
                    "face",
                    None,
                    "hem",
                    plate(
                        [
                            (sg * x, y)
                            for x, y in [(8, 6), (11, 3), (17, 11), (18, 16), (9, 12)]
                        ],
                        2,
                    ),
                    parent="jaw",
                    pos=(0, 0, 2),
                )
    if stage == "surface":
        # A small clasp rides a sloping triangle on the collar even during V4 fabric strain.
        if "collar" in {c.id for c in d.components}:
            clasp = component(
                "collar-seal",
                "ornament",
                None,
                "brass",
                plate([(-2, 0), (0, -3), (2, 0), (0, 3)], 1),
                parent="collar",
                lod=64,
            )
            rows.append(
                Component.model_validate(
                    clasp.model_dump()
                    | {"anchor": {"face": 6, "weights": [0.25, 0.25, 0.5]}}
                )
            )
        for j in range(cut.fasteners):
            add(
                "clasp-" + str(j),
                "ornament",
                None,
                "brass",
                plate([(0, 2), (2.2, 0), (0, -2), (-2.2, 0)], 1.2),
                parent="coat-panel-0",
                pos=(-5 - j * 0.65, 26 - j * 16 / max(1, cut.fasteners - 1), 2),
                lod=64,
            )
        if i == 0:
            for n, s in enumerate((-1, 1)):
                add(
                    "wing-eye-" + str(n),
                    "ornament",
                    None,
                    "enamel",
                    plate(
                        [
                            (s * x, y)
                            for x, y in [(15, 9), (29, 25), (37, 28), (31, 16), (21, 7)]
                        ],
                        1,
                    ),
                    parent=("west-sail" if s < 0 else "east-sail"),
                    pos=(0, 0, 3.2),
                )
    return rows
