"""Telemetry from the same solved pose used to render the sprite."""

import numpy as np
from PIL import Image, ImageDraw
from ..render import project
from ..rig import joints
from ..model import weapon_tip
from .solver import Performer

LINKS = [
    ("root", "spine"),
    ("spine", "chest"),
    ("chest", "neck"),
    ("neck", "head"),
    ("chest", "cloak"),
    ("cloak", "capeTip"),
]
for s in "LR":
    LINKS += [
        ("root", s + "hip"),
        (s + "hip", s + "knee"),
        (s + "knee", s + "foot"),
        (s + "foot", s + "toe"),
        ("chest", s + "clavicle"),
        (s + "clavicle", s + "arm"),
        (s + "arm", s + "elbow"),
        (s + "elbow", s + "hand"),
    ]


def analyze(dna, plan, times, intensity=1):
    solver = Performer(
        dna,
        dna.hierarchy() if dna.version == "character-dna/2" else joints(dna),
        plan,
        intensity,
    )
    rows = []
    for value in times:
        t = float(value)
        pose = solver.sample(t)
        w = pose.world

        def point(v):
            return np.round(v, 4).tolist()

        tip = [*weapon_tip(dna), 1]
        feet = {}
        for side, (target, _, planted, pivot) in pose.contacts.items():
            actual = (w[side + "foot"] @ [*pivot, 1])[:3]
            travel = (
                t * plan.gait.distance * solver.travel_scale * intensity
                if plan.gait
                else 0.0
            )
            plant = (
                int(np.floor(t + (side == "R") * 0.5))
                if plan.gait
                else sum(step.side == side and step.end <= t for step in plan.steps)
            )
            feet[side] = dict(
                plant=plant,
                anchor=point(actual + [0, 0, travel - pivot[2]]),
                planted=bool(planted),
                sole=point(actual),
                ankle_error_cm=round(
                    float(np.linalg.norm(w[side + "foot"][:3, 3] - target)), 4
                ),
            )
        rows.append(
            dict(
                t=round(float(t), 5),
                phase=pose.phase,
                feet=feet,
                travel=round(float(travel), 4),
                com=point(pose.com),
                weapon=point((w["Rhand"] @ tip)[:3]),
                joints={k: point(m[:3, 3]) for k, m in w.items()},
            )
        )
    return rows


def diagnostics(rows):
    """Compare the same sole landmark only within the same uninterrupted stance."""
    anchors = {}
    slip = penetration = reach = 0.0
    for row in rows:
        for side, foot in row["feet"].items():
            penetration = max(penetration, -foot["sole"][1])
            if foot["planted"]:
                key = (side, foot["plant"])
                p = np.array(foot["anchor"])
                slip = max(slip, float(np.linalg.norm(p - anchors.setdefault(key, p))))
                reach = max(reach, foot["ankle_error_cm"])
    centres = np.array([row["com"] for row in rows])
    return dict(
        max_stance_drift_cm=round(slip, 4),
        max_ground_penetration_cm=round(penetration, 4),
        max_stance_ik_error_cm=round(reach, 4),
        com_range_cm=np.ptp(centres, axis=0).round(3).tolist(),
    )


def debug_image(row, dna, size, yaw):
    im = Image.new("RGBA", size)
    draw = ImageDraw.Draw(im)

    def xy(v):
        p = np.array(v, dtype=float)
        p[1] *= dna.height
        return tuple(project(p[None], size, yaw)[0][0, :2])

    for a, b in LINKS:
        draw.line(
            [xy(row["joints"][a]), xy(row["joints"][b])],
            fill="#62ccd2",
            width=max(1, min(size) // 100),
        )
    for side, foot in row["feet"].items():
        x, y = xy(foot["sole"])
        draw.ellipse(
            (x - 2, y - 2, x + 2, y + 2),
            fill="#9bfa72" if foot["planted"] else "#ff8677",
        )
    for v, color in [(row["com"], "#ffc64a"), (row["weapon"], "#ff68bd")]:
        x, y = xy(v)
        draw.ellipse((x - 2, y - 2, x + 2, y + 2), fill=color)
    return im
