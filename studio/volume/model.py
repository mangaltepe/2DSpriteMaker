"""Lofted profiles, sewn panels, embossed ornaments and ridged equipment."""

from dataclasses import dataclass
from math import pi
import numpy as np
from .rig import joints

# Centres of the terminal mesh sections in right-hand coordinates (cm).
WEAPON_TIPS = {"staff": (7, 73, 2), "sword": (22, 57, 4), "dagger": (17, 31, 4)}


@dataclass
class Mesh:
    joint: str
    layer: str
    material: str
    vertices: np.ndarray
    faces: np.ndarray
    smooth: bool
    component: str = ""
    minimum_pixels: int = 16
    organic: bool = True
    anchor: tuple | None = None
    skin: object | None = None


class Model:
    def __init__(self, d):
        self.d = d
        if d.version == "character-dna/2":
            self.rig = d.hierarchy()
            self.meshes = d.meshes()
            return
        self.rig = joints(d)
        self.meshes = []
        self.rng = np.random.default_rng(d.seed)
        self.body()
        self.costume()
        self.head()
        self.weapon()
        self.insignia()
        tailoring = self.rng.uniform(0.95, 1.06)
        for mesh in self.meshes:
            if mesh.layer in ("cape", "ornament"):
                mesh.vertices[:, 0] *= tailoring

    def loft(self, j, l, m, rings, n=12, pleat=0, smooth=True):
        # Each section independently controls its radii and its 3D centre.
        rings = sorted(rings, key=lambda row: row[0])
        a = np.arange(n) * 2 * pi / n
        wave = 1 + pleat * np.cos(a * 6)
        verts = []
        for y, rx, rz, *offset in rings:
            x, z = offset or (0, 0)
            verts.extend(
                zip(x + rx * wave * np.cos(a), np.full(n, y), z + rz * wave * np.sin(a))
            )
        faces = []
        for k in range(len(rings) - 1):
            for i in range(n):
                a0 = k * n + i
                b = k * n + (i + 1) % n
                faces.extend([(a0, a0 + n, b + n), (a0, b + n, b)])
        for i in range(1, n - 1):
            base = n * (len(rings) - 1)
            faces.extend([(0, i, i + 1), (base, base + i + 1, base + i)])
        self.meshes.append(Mesh(j, l, m, np.array(verts), np.array(faces), smooth))

    def panel(self, j, l, m, points, thickness=1):
        """Bevelled repoussé plate with a raised ridge and a closed back."""
        p = np.asarray(points, dtype=float)
        center = p.mean(axis=0)
        inner = center + (p - center) * 0.78
        inner[:, 2] += thickness * 0.65
        n = len(p)
        verts = np.vstack((p, inner, center + [0, 0, thickness], p - [0, 0, thickness]))
        faces = []
        for i in range(n):
            k = (i + 1) % n
            faces.extend(
                [
                    (i, k, n + k),
                    (i, n + k, n + i),
                    (n + i, n + k, 2 * n),
                    (i, 2 * n + 1 + i, 2 * n + 1 + k),
                    (i, 2 * n + 1 + k, k),
                ]
            )
        for i in range(1, n - 1):
            faces.append((2 * n + 1, 2 * n + 1 + i + 1, 2 * n + 1 + i))
        self.meshes.append(Mesh(j, l, m, verts, np.array(faces), False))

    def band(self, j, l, m, y, rx, rz, h=2, x=0, z=0):
        self.loft(
            j,
            l,
            m,
            [
                (y, rx * 0.97, rz * 0.97, x, z),
                (y + 0.4, rx, rz, x, z),
                (y + h, rx, rz, x, z),
            ],
            16,
        )

    def body(self):
        d = self.d
        b = d.breadth
        self.loft(
            "spine",
            "anatomy",
            "skin",
            [
                (0, 12 * b, 7),
                (14, 14 * b, 8),
                (35, 18 * b, 10),
                (45, 16 * b, 8),
                (48, 6, 5),
            ],
        )
        self.loft("spine", "anatomy", "skin", [(44, 5.5, 5), (58, 5, 5)])
        self.loft(
            "root",
            "clothes",
            "lining",
            [(-10, 14 * b, 8), (0, 16 * b, 10), (10, 12 * b, 8)],
        )
        for s, p in [(-1, "L"), (1, "R")]:
            self.loft(
                p + "hip",
                "clothes",
                "lining",
                [(-41, 5, 5, 2 * s, 1), (-26, 6.5, 6.5, s, 1), (-9, 9, 9), (3, 8, 8)],
            )
            self.loft(
                p + "knee",
                "clothes",
                "lining",
                [
                    (-39, 4.3, 4, 2 * s, 1),
                    (-19, 5.7, 6, 1 * s, -1),
                    (-8, 6.5, 6.6),
                    (2, 5, 5),
                ],
            )
            self.loft(
                p + "knee",
                "clothes",
                "leather",
                [
                    (-38, 5.3, 5.2, 2 * s, 0),
                    (-22, 5.7, 6, s, 0),
                    (-9, 7, 7),
                    (-7, 6.4, 6.5),
                ],
            )
            for y in (-25, -12):
                self.band(
                    p + "knee",
                    "ornament",
                    "gold" if d.build == "sentinel" else "ink",
                    y,
                    6.3 if y < -20 else 7,
                    6.8,
                    1.6,
                    s,
                    0,
                )
            self.loft(
                p + "foot",
                "clothes",
                "leather",
                [
                    (-5.8, 6, 10.5, 0, 4),
                    (-4, 6.4, 11.5, 0, 4),
                    (0, 6, 10, 0, 3),
                    (4, 4.5, 5, 0, -1),
                ],
            )
            self.band(p + "foot", "clothes", "ink", -6, 6.4, 11, 1.5, 0, 4)
            self.loft(
                p + "arm",
                "clothes",
                "cloth",
                [
                    (-25, 4.7, 4.6, s * 4, 1),
                    (-14, 6, 6, s * 2, 0),
                    (-5, 7.7, 7),
                    (3, 6, 6),
                ],
            )
            self.loft(
                p + "elbow",
                "clothes",
                "leather",
                [(-22, 4, 4, s * 3, 4), (-10, 5.1, 5.3, s, 2), (1, 5.2, 5)],
            )
            self.band(p + "elbow", "ornament", "gold", -19, 4.6, 4.6, 1.8, s * 2.7, 3.6)
            self.loft(
                p + "hand",
                "anatomy",
                "skin",
                [(-8, 2.4, 3.1, s, 2), (-5, 3.8, 4.3, s, 2), (0, 3.6, 4.1), (3, 3, 3)],
            )
            if d.build == "sentinel":
                self.loft(
                    p + "knee",
                    "armor",
                    "steel",
                    [
                        (-33, 2, 2, s * 2, 4),
                        (-18, 4.7, 4, s, 4),
                        (-4, 6.4, 4.5, 0, 4),
                        (3, 4.2, 3, 0, 4),
                    ],
                    8,
                    smooth=False,
                )
                self.loft(
                    p + "elbow",
                    "armor",
                    "steel",
                    [(-17, 3.6, 3, s * 2, 4), (-5, 5.5, 4, s, 3), (3, 4, 4, 0, 3)],
                    8,
                )
        self.loft(
            "spine",
            "clothes",
            "cloth",
            [
                (-4, 13 * b, 9),
                (8, 13 * b, 9),
                (27, 17 * b, 10.3),
                (36, 19 * b, 10.5),
                (43, 16 * b, 8.6),
                (46, 7, 6),
            ],
        )

    def costume(self):
        d = self.d
        b = d.breadth
        if d.build == "arcanist":
            self.loft(
                "root",
                "clothes",
                "cloth",
                [
                    (-70, 23, 17, 0, -2),
                    (-66, 23, 17, 0, -2),
                    (-40, 19, 14),
                    (-8, 15, 10),
                    (10, 13, 9),
                ],
                30,
                0.085,
            )
            self.loft(
                "root",
                "ornament",
                "gold",
                [(-66, 23.3, 17.5, 0, -2), (-63.8, 23, 17.3, 0, -2)],
                30,
                0.085,
            )
            self.panel(
                "root",
                "clothes",
                "lining",
                [(-6, 4, 11), (6, 4, 11), (8, -60, 15), (1, -70, 16), (-6, -60, 15)],
            )
            for y in [-20, -42, -58]:
                self.gem("root", "ornament", "gold", 0, y, 15, 1.8, 4)
            for s, p in [(-1, "L"), (1, "R")]:
                self.loft(
                    p + "arm",
                    "clothes",
                    "cloth",
                    [
                        (-26, 9.2, 8, s * 4, 0),
                        (-21, 8, 7, s * 3, 1),
                        (-6, 7, 7),
                        (2, 6, 6),
                    ],
                    16,
                    0.04,
                )
                self.band(p + "arm", "ornament", "gold", -25, 9.4, 8.3, 2.1, s * 4)
        elif d.build == "sentinel":
            self.loft(
                "spine",
                "armor",
                "steel",
                [
                    (7, 12 * b, 9),
                    (12, 15 * b, 11),
                    (26, 19 * b, 13),
                    (36, 20 * b, 12),
                    (42, 16 * b, 9),
                    (45, 7, 6),
                ],
                14,
            )
            for y in [3, 9, 15]:
                self.loft(
                    "spine",
                    "armor",
                    "steel",
                    [(y, 15.5 * b, 10.6), (y + 2, 16 * b, 11.4), (y + 6, 14 * b, 10.8)],
                    14,
                )
            self.panel(
                "spine",
                "ornament",
                "gold",
                [
                    (-13, 36, 9),
                    (-3, 32, 13),
                    (0, 36, 14),
                    (3, 32, 13),
                    (13, 36, 9),
                    (7, 28, 12),
                    (0, 19, 14),
                    (-7, 28, 12),
                ],
            )
            self.gem("spine", "ornament", "lining", 0, 30, 15, 2.5, 4)
            for side, p in [(-1, "L"), (1, "R")]:
                for y, r in [(-9, 9), (-5, 10), (0, 11)]:
                    self.loft(
                        p + "arm",
                        "armor",
                        "steel",
                        [
                            (y - 2, r, 8.4, side * 2, 0),
                            (y, r + 0.5, 9, side * 2, 0),
                            (y + 5, r * 0.76, 7.5),
                            (y + 7, r * 0.3, 3.8),
                        ],
                        12,
                    )
                    self.band(
                        p + "arm", "ornament", "gold", y - 2, r + 0.2, 8.7, 1, side * 2
                    )
                self.panel(
                    "root",
                    "armor",
                    "steel",
                    [
                        (side * 5, 3, 10),
                        (side * 14, 4, 6),
                        (side * 19, -15, 8),
                        (side * 9, -20, 11),
                    ],
                )
            self.panel(
                "root",
                "clothes",
                "cloth",
                [(-5, 6, 12), (5, 6, 12), (7, -26, 12), (1, -33, 12), (-6, -28, 12)],
            )
        else:
            self.loft(
                "spine",
                "clothes",
                "leather",
                [(3, 13 * b, 9.8), (16, 14 * b, 10), (36, 18 * b, 11), (40, 14 * b, 9)],
                12,
            )
            self.panel(
                "spine",
                "clothes",
                "lining",
                [(-16, 42, 6), (-9, 44, 8), (13, 9, 10), (8, 6, 11)],
            )
            self.loft(
                "Larm",
                "armor",
                "leather",
                [(-9, 8.8, 8, -2, 0), (-6, 10, 9, -2, 0), (3, 8, 7), (5, 4, 4)],
                10,
            )
            self.panel(
                "root",
                "clothes",
                "cloth",
                [(-14, 8, 6), (-4, 7, 11), (-9, -22, 9), (-18, -32, 4), (-17, -13, 6)],
            )
        self.band("spine", "clothes", "leather", 1, 15 * b, 11.7, 5)
        self.gem("spine", "ornament", "gold", 0, 4, 12.2, 4, 3.3)
        self.loft(
            "root",
            "equipment",
            "leather",
            [
                (-10, 4, 3, -14, 4),
                (-7, 6, 4, -14, 4),
                (1, 6, 4, -14, 4),
                (4, 4, 3, -14, 4),
            ],
            8,
        )
        if d.cloak != "none":
            long = d.cloak == "split"
            rows = []
            n = 22
            for u in [0, 0.12, 0.45, 0.76, 1]:
                for a in np.linspace(-1, 1, n):
                    taper = 0.72 + u * 0.47
                    x = a * (26 if d.build == "sentinel" else 23) * taper
                    y = (
                        -u * (103 if long else 36)
                        + 4 * a * a
                        + (4 * np.cos(11 * a) if u == 1 else 0)
                    )
                    z = -4 - u * 8 + 12 * a * a + 2.5 * np.cos(11 * a)
                    if d.build == "scout":
                        x -= u * 7
                        y += u * a * 17
                    rows.append((x, y, z))
            f = [
                (j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1)
                for j in range(4)
                for i in range(n - 1)
            ]
            f += [
                (j * n + i, (j + 1) * n + i + 1, j * n + i + 1)
                for j in range(4)
                for i in range(n - 1)
            ]
            self.meshes.append(
                Mesh("cloak", "cape", "cloth", np.array(rows), np.array(f), True)
            )
        self.band("spine", "clothes", "lining", 43, 9, 7, 4)
        for s in [-1, 1]:
            self.gem("spine", "ornament", "gold", s * 10, 40, 8, 2.4, 2.8)

    def gem(self, j, l, m, x, y, z, w, h):
        self.panel(
            j,
            l,
            m,
            [(x, y + h, z), (x + w, y, z), (x, y - h, z), (x - w, y, z)],
            max(0.8, w * 0.42),
        )

    def head(self):
        d = self.d
        w = d.face_width
        self.loft(
            "head",
            "face",
            "skin",
            [
                (1, 3, 3.5, 0, 2),
                (4, 6.8 * w, 6, 0, 1),
                (12, 9 * w, 8, 0, 1),
                (17, 8.7 * w, 8),
                (22, 6.3 * w, 6),
            ],
            16,
        )
        self.panel(
            "head",
            "face",
            "skin",
            [(-1.3, 13, 8), (1, 13, 8), (2, 8, 10), (0, 7, 11), (-2, 8, 10)],
            1,
        )
        for s in [-1, 1]:
            self.panel(
                "head",
                "face",
                "ink",
                [
                    (s * 1.8, 13, 8.7),
                    (s * 6.8, 14, 7.3),
                    (s * 6, 11.5, 8.2),
                    (s * 2, 11, 9),
                ],
            )
            self.gem("head", "face", "bone", s * 4, 12, 9, 1.3, 0.85)
        if d.headwear == "visor":
            self.loft(
                "head",
                "armor",
                "steel",
                [
                    (1, 6, 6),
                    (6, 8.8, 9),
                    (17, 10, 10),
                    (22, 8.8, 8.4),
                    (26, 4, 4),
                    (27, 0.9, 0.9),
                ],
                12,
            )
            for s in [-1, 1]:
                self.panel(
                    "head",
                    "armor",
                    "ink",
                    [
                        (0, 15, 10.5),
                        (s * 9, 17, 6.4),
                        (s * 8, 13, 7.8),
                        (s * 2, 11.8, 10.6),
                    ],
                )
                self.panel(
                    "head",
                    "ornament",
                    "gold",
                    [(0, 17, 10.8), (s * 8.8, 19, 6), (s * 7, 16.7, 8), (0, 14, 11.8)],
                )
            self.gem("head", "armor", "steel", 0, 10, 10.8, 2.5, 8)
            self.loft(
                "head",
                "ornament",
                "cloth",
                [
                    (17, 2, 2, -2, -12),
                    (21, 3, 4, -2, -10),
                    (26, 3.6, 5, 0, -6),
                    (30, 2.8, 7, 0, -2),
                    (32, 1, 2, 0, 0),
                ],
                10,
            )
        else:
            self.loft(
                "head",
                "hair",
                "hair",
                [(17, 9.3, 8.9), (21, 8.5, 8), (24, 5.5, 5), (25, 1, 1)],
                14,
            )
            for i in range(11):
                a = pi * (0.85 + 1.3 * i / 10)
                x = 8 * np.cos(a)
                z = 7 * np.sin(a)
                length = self.rng.uniform(6, 14) + (8 if d.hair == "braided" else 0)
                self.loft(
                    "head",
                    "hair",
                    "hair",
                    [
                        (16 - length, 1, 1, x + 1.2, z - 2),
                        (12, 2.6, 3, x, z),
                        (19, 3.3, 3, x - 0.5, z),
                    ],
                    7,
                )
            if d.hair == "silver beard":
                self.loft(
                    "head",
                    "hair",
                    "hair",
                    [
                        (-11, 1, 1, 1, 8),
                        (-4, 4, 3, 0, 7),
                        (3, 6.5, 4, 0, 6),
                        (7, 6, 2.5, 0, 6),
                    ],
                    12,
                    0.06,
                )
            if d.headwear == "hat":
                self.loft(
                    "head",
                    "clothes",
                    "cloth",
                    [
                        (16, 20, 16, -1, 0),
                        (18, 20, 16, -1, 0),
                        (21, 12, 10),
                        (29, 9, 8, 1, -1),
                        (39, 5, 4.5, 4, -2),
                        (45, 2.6, 2.5, 8, -3),
                        (46, 0.5, 0.5, 13, -4),
                    ],
                    18,
                    0.025,
                )
                self.band("head", "ornament", "gold", 20.5, 12.6, 11, 2.2)
                self.gem("head", "ornament", "crystal", 0, 23, 11, 2.2, 4)
            if d.headwear == "hood":
                self.loft(
                    "head",
                    "clothes",
                    "cloth",
                    [
                        (1, 9, 7, 0, -3),
                        (11, 11, 9.3, 0, -3),
                        (20, 10, 10, 0, -2),
                        (26, 7, 7, -2, -3),
                        (29, 2, 2, -6, -4),
                    ],
                    14,
                )
                self.panel(
                    "head",
                    "clothes",
                    "cloth",
                    [
                        (-10, 16, 4),
                        (-7, 22, 8),
                        (0, 25, 9),
                        (9, 18, 6),
                        (8, 15, 9),
                        (2, 17, 11),
                        (-5, 14.5, 10),
                    ],
                )
                self.loft(
                    "head",
                    "clothes",
                    "lining",
                    [(1, 6, 6), (4, 8.5, 8.5), (9, 8.5, 9.4, 0, 1)],
                    14,
                )

    def weapon(self):
        d = self.d
        tip_x, tip_y, tip_z = WEAPON_TIPS[d.weapon]
        if d.weapon == "staff":
            self.loft(
                "Rhand",
                "equipment",
                "wood",
                [
                    (-43, 1.3, 1.5, 4, 2),
                    (-16, 2, 1.8, 2, 2),
                    (4, 1.5, 1.6, 0, 2),
                    (32, 2, 1.6, 3, 3),
                    (58, 2.7, 2.5, 7, 2),
                ],
                8,
            )
            for s in [-1, 1]:
                self.loft(
                    "Rhand",
                    "equipment",
                    "gold",
                    [
                        (55, 2.5, 2, 7, 2),
                        (61, 2, 2, 7 + s * 4, 2),
                        (70, 1, 1, 7 + s * 5, 2),
                        (73, 0.3, 0.5, 7 + s * 3, 2),
                    ],
                    7,
                )
            self.loft(
                "Rhand",
                "equipment",
                "crystal",
                [
                    (59, 0.5, 0.5, 7, 2),
                    (65, 4.5, 4, 7, 2),
                    (tip_y, 0.5, 0.5, tip_x, tip_z),
                ],
                6,
                smooth=False,
            )
        else:
            long = d.weapon == "sword"
            self.loft(
                "Rhand",
                "equipment",
                "leather",
                [(-8, 1.6, 1.6, -2, 2), (5, 2, 2, 2, 2)],
                8,
            )
            self.panel(
                "Rhand",
                "equipment",
                "gold",
                [(-6, 4, 3), (2, 8, 3), (11, 7, 3), (10, 4, 3), (2, 5, 3), (-5, 2, 3)],
                2,
            )
            self.loft(
                "Rhand",
                "equipment",
                "steel",
                [
                    (6, 2.6, 1.6, 2, 2),
                    (12, 4.4, 2.3, 4, 2),
                    (37 if long else 21, 3.3, 1.8, 14 if long else 10, 3),
                    (tip_y, 0.25, 0.25, tip_x, tip_z),
                ],
                4,
                smooth=False,
            )

    def insignia(self):
        """Signature silhouettes: fluted shield, embroidered stole, travel harness."""
        if self.d.build == "sentinel":
            # Shield surfaces follow a convex cross-section. The boss and border
            # catch light independently from the dark face of the shield.
            contour = [
                (-10, 18),
                (0, 22),
                (11, 17),
                (12, 5),
                (8, -10),
                (0, -22),
                (-8, -11),
                (-12, 4),
            ]
            for size, mat, offset in [
                (1, "gold", 0),
                (0.88, "steel", 1.8),
                (0.72, "lining", 3.5),
            ]:
                self.panel(
                    "Lhand",
                    "equipment",
                    mat,
                    [
                        (x * size - 4, y * size + 1, 10 + offset - abs(x) * 0.30)
                        for x, y in contour
                    ],
                    2.5,
                )
            self.gem("Lhand", "ornament", "gold", -4, 2, 17, 3.3, 14)
            self.gem("Lhand", "ornament", "gold", -4, 4, 16, 7, 2.8)
            for side in (-1, 1):
                self.panel(
                    "head",
                    "armor",
                    "steel",
                    [
                        (side * 7, 18, 4),
                        (side * 10, 18, 1),
                        (side * 15, 28, -3),
                        (side * 14, 19, 0),
                        (side * 9, 12, 5),
                    ],
                    1.6,
                )
            self.loft(
                "head",
                "ornament",
                "cloth",
                [
                    (11, 1, 1, -3, -17),
                    (17, 2.8, 4, -3, -15),
                    (22, 3, 6, -2, -12),
                    (28, 3.4, 6, -1, -6),
                    (30, 2, 3, 0, 0),
                ],
                12,
            )
            for i in range(3):
                self.panel(
                    "spine",
                    "armor",
                    "steel",
                    [
                        (-12, 26 - i * 5, 11),
                        (0, 22 - i * 5, 14),
                        (12, 26 - i * 5, 11),
                        (9, 21 - i * 5, 12),
                        (0, 17 - i * 5, 14),
                        (-9, 21 - i * 5, 12),
                    ],
                    1.3,
                )
        elif self.d.build == "arcanist":
            for side in (-1, 1):
                self.panel(
                    "spine",
                    "clothes",
                    "lining",
                    [
                        (side * 5, 48, 1),
                        (side * 19, 41, 5),
                        (side * 22, 32, 5),
                        (side * 13, 30, 9),
                        (side * 4, 36, 12),
                    ],
                    1.8,
                )
                self.panel(
                    "spine",
                    "ornament",
                    "gold",
                    [
                        (side * 4, 36, 13),
                        (side * 13, 30, 10),
                        (side * 21, 32, 6),
                        (side * 13, 27, 10),
                    ],
                    1.3,
                )
                self.panel(
                    "root",
                    "clothes",
                    "cloth",
                    [
                        (side * 9, 6, 9),
                        (side * 16, -23, 11),
                        (side * 23, -66, 8),
                        (side * 15, -60, 14),
                        (side * 7, -30, 15),
                    ],
                    1.5,
                )
                self.panel(
                    "root",
                    "ornament",
                    "gold",
                    [
                        (side * 7, -30, 16),
                        (side * 14, -58, 15),
                        (side * 22, -65, 9),
                        (side * 13, -61, 15),
                    ],
                    1,
                )
            self.gem("spine", "ornament", "crystal", 0, 33, 14, 3.3, 5.4)
            # Suspended leather-bound grimoire with a contrasting page block.
            for j, (w, h, z, mat) in enumerate(
                [
                    (7.2, 10, 4, "leather"),
                    (6.6, 9.5, 6, "bone"),
                    (7.3, 10, 7, "leather"),
                ]
            ):
                self.panel(
                    "Lhand",
                    "equipment",
                    mat,
                    [
                        (-w - 1, h, z),
                        (w - 1, h + 2, z),
                        (w + 1, -h + 2, z),
                        (-w + 1, -h, z),
                    ],
                    1,
                )
            self.gem("Lhand", "ornament", "gold", 0, 1, 9, 3, 5)
        else:
            self.loft(
                "spine",
                "clothes",
                "cloth",
                [(36, 13, 8, 0, 1), (41, 17, 11, 0, 1), (46, 13, 10), (50, 7, 7)],
                16,
                0.05,
            )
            self.panel(
                "spine",
                "clothes",
                "cloth",
                [(-15, 43, 6), (-8, 43, 10), (2, 37, 13), (-3, 30, 13), (-10, 34, 11)],
                2,
            )
            self.panel(
                "Larm",
                "clothes",
                "cloth",
                [(-5, 2, 1), (-10, -3, 3), (-10, -23, 1), (-6, -18, 2), (-2, -11, 5)],
                1.3,
            )
            self.band("root", "clothes", "lining", 4, 14, 11.5, 4.8)
            for i in range(3):
                self.gem(
                    "spine", "ornament", "gold", -4 + 3 * i, 28 - 4 * i, 12, 1.6, 1.7
                )
            self.panel(
                "Rhand",
                "equipment",
                "steel",
                [
                    (1, 7, 4),
                    (6, 9, 4),
                    (12, 16, 4),
                    (22, 28, 3),
                    (17, 16, 4),
                    (9, 7, 4),
                ],
                1.7,
            )


def weapon_tip(dna):
    return dna.tip if dna.version == "character-dna/2" else WEAPON_TIPS[dna.weapon]
