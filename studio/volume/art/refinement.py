"""Camera-aware gesture candidates and palette-preserving pixel contours."""

import numpy as np


def choose_gesture(target, chest, screen, other_hand, head, solve, strength, scale):
    """Evaluate bounded target edits using the actual reachable elbow and hand.

    solve(candidate) returns world-space elbow and hand locations. The score
    rewards readable gestures, avoids overlap with the face and opposite hand,
    and penalizes deviation from the director's target.
    """
    target = np.asarray(target, dtype=float)
    if strength <= 0:
        return target.copy()
    local_x = chest[:3, :3].T @ screen
    local_y = chest[:3, :3].T @ np.array([0., 1., 0.])
    center = chest[:3, 3]
    step = min(6.0, 6.0 * strength)

    def projected(p):
        v = p - center
        return np.array([v @ screen, v[1]]) * scale

    face, opposite = projected(head), projected(other_hand)
    candidates = [target]
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, 1), (1, 1)):
        candidates.append(np.clip(target + step * (dx * local_x + dy * local_y), -150, 150))

    def score(candidate):
        elbow, hand = map(projected, solve(candidate))
        separation = min(np.linalg.norm(hand - opposite), 18 * scale)
        face_gap = min(np.linalg.norm(hand - face), 22 * scale)
        arm_readability = min(np.linalg.norm(hand - elbow), 22 * scale)
        outside = min(abs(hand[0]), 25 * scale)
        return (0.8 * separation + 0.9 * face_gap + 0.6 * arm_readability
                + 0.45 * outside - 0.55 * np.linalg.norm(candidate - target) * scale)

    return max(candidates, key=score).copy()


def contour_shade(depth, pixel, material, shade, normal, strength):
    """Darken selected silhouette/recessed material edges using existing ramps.

    Only covered pixels are modified. No alpha expansion, new colors or
    frame-dependent state. The nearest surface wins at material boundaries.
    """
    if not strength or not len(pixel):
        return shade
    h, w = depth.shape
    ids = np.full((h, w), -1, dtype=int)
    ids.flat[pixel] = material
    dz = np.pad(depth, 1, constant_values=-999.)
    mi = np.pad(ids, 1, constant_values=-1)
    z = depth.ravel()[pixel]
    outer = np.zeros(len(pixel), dtype=bool)
    recess = np.zeros(len(pixel), dtype=bool)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        neighbor = dz[1+dy:1+dy+h, 1+dx:1+dx+w].ravel()[pixel]
        label = mi[1+dy:1+dy+h, 1+dx:1+dx+w].ravel()[pixel]
        outer |= label < 0
        recess |= (label >= 0) & (label != material) & (neighbor - z > 3.0)
    ink = strength * (outer * (0.65 + 0.65 * np.maximum(0, normal[:, 0])) + 1.4 * recess)
    return np.maximum(0, shade - np.rint(ink).astype(int))
