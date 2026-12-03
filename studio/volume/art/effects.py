"""Analytic particles and swept geometry in character space; positive camera Z is nearer."""

import numpy as np
from PIL import Image, ImageDraw
from ..render import project, fragments
from ..model import WEAPON_TIPS

SOCKET = {
    "weapon_tip": "Rhand",
    "right_hand": "Rhand",
    "left_hand": "Lhand",
    "right_foot": "Rfoot",
    "left_foot": "Lfoot",
    "root": "root",
}


def ramp(hexcolor):
    c = np.array(list(bytes.fromhex(hexcolor[1:])))
    return [
        tuple(v.astype(int)) + (255,)
        for v in [c * 0.36 + [15, 14, 27], c * 0.73, c, c * 0.35 + [163, 157, 143]]
    ]


class Stage:
    def __init__(self, scene, t):
        self.scene = scene
        self.t = t
        self.actors = []
        for cue in scene.cues:
            age = t - cue.time
            if scene.score.periodic:
                age %= 1
            if not 0 <= age < cue.span:
                continue
            u = age / cue.span
            anchor_time = t if cue.space != "world" else cue.time
            anchor = self.anchor(cue, anchor_time)
            vel = np.array(cue.velocity) * scene.score.duration * age
            vel += 0.5 * np.array(cue.acceleration) * (scene.score.duration * age) ** 2
            if cue.space == "bone":
                vel = scene.sample(t).world[SOCKET[cue.attachment]][:3, :3] @ vel
            origin = anchor + vel
            origin[1] += 0.5 * cue.gravity * (age * scene.score.duration) ** 2
            self.actors.append((cue, u, origin))

    def anchor(self, cue, t):
        w = self.scene.sample(t).world[SOCKET[cue.attachment]]
        local = np.array(cue.offset, dtype=float)
        if cue.attachment == "weapon_tip":
            local += WEAPON_TIPS[self.scene.renderer.d.weapon]
        if cue.attachment.endswith("_foot"):
            local[1] -= 5
        p = (w @ [*local, 1])[:3]
        p[1] *= self.scene.renderer.d.height
        return p

    def lights(self):
        for c, u, p in self.actors:
            if c.light:
                power = (
                    (
                        np.sin(np.pi * u) ** 0.6
                        if c.kind == "charge"
                        else (1 - u) ** 0.65
                    )
                    * c.light
                    * c.strength
                )
                yield p, c.color, power

    def draw(self, depth):
        scene = self.scene
        size = scene.size
        scale = min(size) / 216
        layers = {
            name: Image.new("RGBA", size) for name in ("shadow", "trail", "particles")
        }

        def screen(points):
            return project(np.atleast_2d(points), size, scene.yaw)[0]

        def visible_at(surface, z, mode):
            if mode == "behind":
                return surface < -900
            if mode == "foreground":
                return np.ones_like(surface, dtype=bool)
            return surface <= z + 0.25

        def shape(name, points, color, width=0):
            v = screen(points)
            xy = v[:, :2]
            pad = max(width, 1) + 1
            lo = np.maximum(0, np.floor(xy.min(axis=0) - pad).astype(int))
            hi = np.minimum(size, np.ceil(xy.max(axis=0) + pad + 1).astype(int))
            if np.any(hi <= lo):
                return
            mask = Image.new("L", tuple(hi - lo))
            draw = ImageDraw.Draw(mask)
            pts = [tuple(a) for a in np.rint(xy - lo).astype(int)]
            if width:
                draw.line(pts, fill=255, width=width)
            else:
                draw.polygon(pts, fill=255)
            x, y = lo
            xx, yy = hi
            visible = (np.asarray(mask) > 0) & visible_at(
                depth[y:yy, x:xx], v[:, 2].mean(), c.depth
            )
            layers[name].paste(
                color,
                (int(x), int(y), int(xx), int(yy)),
                Image.fromarray(np.uint8(visible) * 255),
            )

        art = scene.plan.art
        if art.shadow:
            pose = scene.sample(self.t)
            for side in "LR":
                foot = pose.world[side + "foot"][:3, 3]
                x, y, z = screen([[foot[0], 0, foot[2]]])[0]
                radius = max(1, scale * 12 * max(0.32, 1 - foot[1] / 70))
                ImageDraw.Draw(layers["shadow"]).ellipse(
                    (x - radius, y - scale * 2, x + radius, y + scale * 2),
                    fill=(32, 27, 46, round(105 * art.shadow)),
                )
        for c, u, p in self.actors:
            colors = (
                ramp(c.color)
                if c.ramp is None
                else [
                    tuple(bytes.fromhex(hexcolor[1:])) + (255,) for hexcolor in c.ramp
                ]
            )
            alpha = int(
                85 * round(3 * ((1 - u) * c.opacity_curve[0] + u * c.opacity_curve[1]))
            )
            colors = [col[:3] + (alpha,) for col in colors]
            span_size = (1 - u) * c.size_curve[0] + u * c.size_curve[1]
            if not (c.strength and alpha and span_size):
                continue
            if c.kind == "trail":
                power = art.smear * c.strength * scene.factors[3]
                if not power:
                    continue
                # Successive hilt/tip sections give the ribbon its real depth and taper.
                sections = []
                times = np.linspace(
                    max(self.t - u * c.span, self.t - 0.115 * power), self.t, 8
                )
                for i, t in enumerate(times):
                    bone = {
                        "right_hand": "Relbow",
                        "left_hand": "Lelbow",
                        "right_foot": "Rknee",
                        "left_foot": "Lknee",
                    }.get(c.attachment, SOCKET[c.attachment])
                    hand = scene.sample(t).world[bone]
                    tip = self.anchor(c, t)
                    grip = hand[:3, 3].copy()
                    grip[1] *= scene.renderer.d.height
                    breadth = (i / 7) ** 0.75 * 0.60 * power * (1 - u**3) * span_size
                    sections.extend([tip, tip + (grip - tip) * breadth])
                v = screen(sections)
                if np.linalg.norm(v[-2, :2] - v[0, :2]) < 1.5:
                    continue
                faces = np.array(
                    [
                        (j, j + 1, j + 2) if j % 2 == 0 else (j, j + 2, j + 1)
                        for j in range(14)
                    ]
                )
                pix, face, z, _ = fragments(v, faces, *size)
                visible = visible_at(depth.ravel()[pix], z, c.depth)
                arr = np.array(layers["trail"])
                color = np.array(colors, dtype=np.uint8)[np.minimum(2, face // 5)]
                arr.reshape(-1, 4)[pix[visible]] = color[visible]
                layers["trail"] = Image.fromarray(arr)
                continue
            strength = art.particles * c.strength
            if not strength:
                continue
            rng = np.random.default_rng(scene.renderer.d.seed + c.seed)
            count = max(1, round((12 if c.kind == "charge" else 9) * strength))

            def gem(center, radius, col):
                radius *= span_size
                dx = scene.horizontal * max(0.8 / scale, radius)
                dy = np.array([0, max(0.8 / scale, radius * 1.3), 0])
                shape(
                    "particles",
                    [center + dx, center + dy, center - dx, center - dy],
                    col,
                )

            if c.kind in ("charge", "fire", "projectile"):
                radius = (
                    4 + 10 * u if c.kind == "charge" else 14 * (1 - u) ** 0.60
                ) * strength
                if c.kind == "charge":
                    for bend in (-1, 1):
                        arc = []
                        for theta in np.linspace(u * 7 + bend, u * 7 + bend + 1.9, 9):
                            arc.append(
                                p
                                + scene.horizontal * np.cos(theta) * (radius + 5)
                                + [0, np.sin(theta) * (radius + 5) * 0.8, bend * 2]
                            )
                        shape("particles", arc, colors[1], 1)
                if c.kind == "fire":
                    drift = np.array(c.velocity) * -0.16
                    for i in range(3):
                        spread = scene.horizontal * ((i - 1) * radius * 0.53)
                        tongue = [
                            p + spread + scene.horizontal * radius * 0.5,
                            p + spread + drift * (1.3 + 0.35 * i) + [0, 7 + i * 2, 0],
                            p + spread - scene.horizontal * radius * 0.5,
                        ]
                        shape("particles", tongue, colors[1 + i % 2])
                gem(p, radius + 2, colors[1])
                gem(p + scene.horizontal, radius * 0.7, colors[2])
                gem(p + [0, 1, 0], radius * 0.36, colors[3])
                seed_angle = rng.uniform(0, 2 * np.pi)
                for i in range(count):
                    phase = (u * 1.65 + i / count) % 1
                    angle = i * 2.4 + u * 3 + seed_angle
                    if c.kind == "charge":
                        dist = (1 - phase) * 19 + radius
                        q = p + np.array(
                            [
                                np.cos(angle) * dist,
                                np.sin(angle) * dist,
                                0.4 * dist * np.sin(angle * 2),
                            ]
                        )
                    else:
                        q = (
                            p
                            - np.array(c.velocity) * phase * 0.27
                            + np.array(
                                [np.cos(angle) * 4, phase * 12, np.sin(angle) * 4]
                            )
                        )
                    gem(q, 1.3 * (1 - phase) * strength, colors[1 + i % 2])
            elif c.kind == "lightning":
                start = self.anchor(c, c.time)
                direction = p - start
                if np.linalg.norm(direction) < 10:
                    direction = scene.horizontal * (-27) + [0, 18, 0]
                pts = [
                    start
                    + direction * f
                    + np.array(
                        [0, np.sin(i * 8 + int(u * 5) * 2) * 6 * np.sin(np.pi * f), 0]
                    )
                    for i, f in enumerate(np.linspace(0, 1, 9))
                ]
                shape("particles", pts, colors[1], max(2, round(scale * 4 * strength)))
                shape("particles", pts, colors[3], 1)
                shape(
                    "particles",
                    [pts[4], pts[4] + [0, 6, 0], pts[5] + [0, 12, 0]],
                    colors[2],
                    1,
                )
            elif c.kind in ("shockwave", "shield"):
                angles = np.linspace(0, 2 * np.pi, 27)
                r = (5 + 26 * u) * strength * span_size
                pts = [
                    p
                    + [
                        r * np.cos(a),
                        r * np.sin(a) if c.kind == "shield" else 0,
                        r * np.sin(a) if c.kind == "shockwave" else 0,
                    ]
                    for a in angles
                ]
                shape("particles", pts, colors[2 if u < 0.55 else 1], 1)
            else:
                for i in range(count):
                    v = rng.uniform([-26, 10, -14], [26, 34, 14])
                    v[0] += np.sin(7 * u + i) * c.turbulence
                    q = p + v * u * (0.55 if c.kind == "dust" else 1.15)
                    q[1] -= 9 * u * u
                    if c.kind == "sparks":
                        shape(
                            "particles",
                            [q, q - v * 0.11 * (1 - u)],
                            colors[3 - i % 3],
                            1,
                        )
                    else:
                        gem(q, (1 - u) * 2, colors[1 + i % 2])
        return layers
