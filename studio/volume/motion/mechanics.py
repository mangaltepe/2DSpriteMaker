"""Smooth anatomical targets and contact-weighted sagittal balance."""

import numpy as np


def smooth01(x):
    u = np.clip(x, 0.0, 1.0)
    return u * u * (3 - 2 * u)


def positive(x, width=2.0):
    """C1 approximation to max(0, x), exact outside the transition band."""
    return max(0.0, x) * smooth01(x / width)


def clear_cross_body(target, sign, breadth):
    """Fade torso clearance in/out rather than snapping at a height threshold."""
    target = np.array(target, dtype=float, copy=True)
    across = 1 - abs(sign * 20 * breadth + target[0]) / (16 * breadth)
    height = smooth01((target[1] + 39) / 8) * smooth01((10 - target[1]) / 8)
    clearance = 12 * smooth01(across)
    target[2] += height * smooth01(across * 4) * positive(clearance - target[2])
    return target


def sagittal_shift(pos, pelvis, rig, ground, loads, max_leg, estimate, grounding):
    """Bounded fore/aft COM proxy correction; fade near the leg reach limit."""
    centers = []
    for ankle, rot, _, pivot in ground.values():
        centers.append(float((ankle + rot @ pivot)[2] - pivot[2]))
    left, right = centers

    def toward(lo, hi):
        return positive(lo - 8 - estimate) - positive(estimate - hi - 8)

    l, r = loads
    correction = (
        l * (1 - r) * toward(left, left)
        + r * (1 - l) * toward(right, right)
        + l * r * toward(min(left, right), max(left, right))
    )
    reach = 0.0
    for side, (ankle, _, _, _) in ground.items():
        delta = (pos + pelvis @ rig[side + "hip"][1] - ankle)[[0, 2]]
        reach = max(reach, np.linalg.norm(delta) / max_leg)
    safety = 1 - smooth01((reach - 0.75) / 0.15)
    return float(np.clip(0.25 * correction, -2.5, 2.5) * grounding * safety)
