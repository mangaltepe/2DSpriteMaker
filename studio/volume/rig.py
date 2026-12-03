from math import sin, cos, pi, radians
import numpy as np
from .spec import Intent


def joints(d):
    joints = {
        "root": (None, (0, 84, 0)),
        "spine": ("root", (0, 7, 0)),
        "head": ("spine", (0, 55, 0)),
        "cloak": ("spine", (0, 49, -8)),
    }
    for side, label in [(-1, "L"), (1, "R")]:
        for name, parent, offset in [
            ("arm", "spine", (side * 20 * d.breadth, 42, 0)),
            ("elbow", "arm", (side * 4, -24, 1)),
            ("hand", "elbow", (side * 3, -21, 4)),
            ("hip", "root", (side * 10 * d.breadth, -1, 0)),
            ("knee", "hip", (side * 2, -39, 1)),
            ("foot", "knee", (side * 2, -38, 0)),
        ]:
            joints[label + name] = (
                parent if parent in ("spine", "root") else label + parent,
                offset,
            )
    return joints


def quat(axis, deg):
    a = radians(deg) * 0.5
    q = np.zeros(4)
    q[0] = cos(a)
    q[axis + 1] = sin(a)
    return q


def mul(a, b):
    return np.r_[
        a[0] * b[0] - a[1:] @ b[1:],
        a[0] * b[1:] + b[0] * a[1:] + np.cross(a[1:], b[1:]),
    ]


def orientation(x, y, z):
    return mul(mul(quat(1, y), quat(0, x)), quat(2, z))


def sampled_rotation(keys, t, intensity):
    from bisect import bisect_right

    index = bisect_right([k.t for k in keys], t)
    if index == 0 or index == len(keys):
        return orientation(
            *(np.array(keys[0 if index == 0 else -1].rotation) * intensity)
        )
    a, b = keys[index - 1 : index + 1]
    q = orientation(*(np.array(a.rotation) * intensity))
    r = orientation(*(np.array(b.rotation) * intensity))
    u = (t - a.t) / (b.t - a.t)
    u = u * u * (3 - 2 * u)
    dot = q @ r
    if dot < 0:
        r = -r
        dot = -dot
    if dot > 0.9995:
        v = q + (r - q) * u
        return v / np.linalg.norm(v)
    theta = np.arccos(np.clip(dot, -1, 1))
    return (sin((1 - u) * theta) * q + sin(u * theta) * r) / sin(theta)


def quaternion_matrix(q):
    w, a, b, c = q
    return np.array(
        [
            [1 - 2 * (b * b + c * c), 2 * (a * b - c * w), 2 * (a * c + b * w)],
            [2 * (a * b + c * w), 1 - 2 * (a * a + c * c), 2 * (b * c - a * w)],
            [2 * (a * c - b * w), 2 * (b * c + a * w), 1 - 2 * (a * a + b * b)],
        ]
    )


def envelope(t, keys):
    for (a, v), (b, w) in zip(keys, keys[1:]):
        if t < b:
            u = np.clip((t - a) / (b - a), 0, 1)
            return v + (w - v) * u * u * (3 - 2 * u)
    return keys[-1][1]


def matrices(rig, motion: Intent, t, intensity=1):
    phase = t * 2 * pi * motion.cycles
    breath = sin(phase)
    angles = {k: np.zeros(3) for k in rig}
    root = np.array([0.0, 0.6 * breath, 0.0])
    angles["spine"][0] = -2 + 1.5 * breath
    angles["Rarm"][:] = [-8, -4, 6]
    angles["Larm"][:] = [-2, 4, -8]
    angles["Relbow"][0] = -19
    angles["Lelbow"][0] = -12
    angles["cloak"][0] = 5 + 2 * sin(phase - 0.5)
    act = motion.action
    if act in ("Walk", "Run"):
        amp = 1 if act == "Walk" else 1.45
        root[:] = [1.5 * breath, -2.6 - 2 * cos(phase * 2), 0.0]
        angles["spine"][:] = [amp * 5, -9 * breath, -3 * breath]
        angles["root"][1] = 6 * breath
        for s, label in [(-1, "L"), (1, "R")]:
            step = s * breath
            lift = max(0, s * cos(phase))
            # Two-link sagittal IK: a grounded stance segment and a raised swing arc.
            z = amp * 16 * step
            down = 74 + root[1] - amp * 12 * lift
            bend = np.arccos(
                np.clip((down * down + z * z - 39**2 - 38**2) / (2 * 39 * 38), -1, 1)
            )
            hip = -np.arctan2(z, down) - np.arctan2(38 * sin(bend), 39 + 38 * cos(bend))
            angles[label + "hip"][0] = np.degrees(hip)
            angles[label + "knee"][0] = np.degrees(bend)
            angles[label + "foot"][0] = -np.degrees(hip + bend)
            angles[label + "arm"][0] = amp * 31 * step
            angles[label + "elbow"][0] = -17 - amp * 15 * lift
        angles["cloak"][0] = 14 + 5 * sin(phase - 0.6)
    elif act in ("Attack", "Cast spell", "Defend"):
        prep = motion.anticipation
        drive = envelope(
            t,
            [
                (0, 0),
                (prep, -0.55),
                (prep + 0.17, 1),
                (max(0.68, prep + 0.2), 0.76),
                (1, 0),
            ],
        )
        lift = envelope(t, [(0, 0), (prep, 1), (0.75, 0.85), (1, 0)])
        angles["spine"][1] = drive * 39 * motion.twist
        angles["Rarm"][:] = [
            -8 - 36 * lift - 51 * drive * motion.reach,
            25 * drive,
            6 + 15 * lift + 40 * drive,
        ]
        angles["Relbow"][0] = -19 - 25 * lift + 34 * drive
        angles["Rhand"][:] = [45 * lift, 20 * drive, -52 * drive]
        root[0] += 3 * drive
        angles["Larm"][0] = -25 - 14 * drive
        angles["cloak"][0] += drive * 13
        if act == "Defend":
            angles["Rarm"][:] = [-65, 46, -18]
        if act == "Cast spell":
            angles["Larm"][:] = [-52, 10, -45 * drive]
    elif act == "Jump":
        root[1] = 20 * sin(pi * t)
        angles["Rhip"][0] = -27 * sin(pi * t)
        angles["Rknee"][0] = 48 * sin(pi * t)
    elif act in ("Dodge", "Hurt", "Death"):
        k = t if act == "Death" else sin(pi * t)
        root[:2] = [8 * k, -14 * k]
        angles["root"][2] = (-68 if act == "Death" else -23) * k
    worlds = {}
    for k, (parent, offset) in rig.items():
        mat = np.eye(4)
        mat[:3, 3] = offset
        if k == "root":
            mat[:3, 3] += root * intensity
        rot = orientation(*np.clip(angles[k] * intensity, -155, 155))
        if k in motion.tracks:
            rot = mul(rot, sampled_rotation(motion.tracks[k], t, intensity))
        mat[:3, :3] = quaternion_matrix(rot)
        worlds[k] = worlds[parent] @ mat if parent else mat
    return worlds


def rest_matrices(rig):
    world = {}
    for name, (parent, offset) in rig.items():
        local = np.eye(4)
        local[:3, 3] = offset
        world[name] = world[parent] @ local if parent else local
    return world
