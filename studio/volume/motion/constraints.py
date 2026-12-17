"""World-space reach and support constraints, in centimetres."""

import numpy as np
from .curves import aim, unit, transform, rotation


def solve_chain(
    start, rotation_at_base, upper, lower, target, pole, min_bend, max_bend
):
    """Law of cosines, an anatomical hinge cone, and a projected pole vector."""
    l1, l2 = np.linalg.norm(upper), np.linalg.norm(lower)
    delta = target - start
    direction = unit(
        delta if np.linalg.norm(delta) > 1e-8 else rotation_at_base @ upper
    )
    limits = np.sqrt(
        l1 * l1 + l2 * l2 + 2 * l1 * l2 * np.cos(np.radians([max_bend, min_bend]))
    )
    dist = np.clip(np.linalg.norm(target - start), *limits)
    along = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    projected = pole - direction * (direction @ pole)
    if np.linalg.norm(projected) < 1e-7:
        axis = np.eye(3)[np.argmin(abs(direction))]
        projected = axis - direction * (direction @ axis)
    perp = unit(projected)
    elbow = start + direction * along + perp * np.sqrt(max(0, l1 * l1 - along * along))
    tip = start + direction * dist
    r1 = aim(rotation_at_base @ upper, elbow - start) @ rotation_at_base
    r2 = aim(r1 @ lower, tip - elbow) @ r1
    return transform(r1, start), transform(r2, elbow), tip


def feet(plan, t, intensity, breadth, travel_scale):
    result = {}
    g = plan.gait
    for label, sign in [("L", -1), ("R", 1)]:
        base = np.array([sign * (10 * breadth + 4), 0.0, sign * 3.0])
        pitch = 0.0
        stance = True
        track = next((f for f in plan.foot_tracks if f.side == label), None)
        if track:
            a,b = next(((a,b) for a,b in zip(track.keys,track.keys[1:]) if a.t <= t <= b.t), (track.keys[-2],track.keys[-1]))
            u = np.clip((t-a.t)/(b.t-a.t),0,1)
            h = u*u*(3-2*u)
            base += intensity*((1-h)*np.asarray(a.offset)+h*np.asarray(b.offset))
            pitch = intensity*((1-h)*a.pitch+h*b.pitch)
            stance = a.contact if u == 0 else b.contact if u == 1 else a.contact and b.contact
        elif g:
            distance = g.distance * travel_scale * intensity
            duty = g.stance
            u = (t + (0 if label == "L" else 0.5)) % 1
            if u < duty:
                base[2] += distance * (duty / 2 - u)
                roll = u / duty
                pitch = (
                    -((1 - min(1, roll / 0.2)) ** 2) * 12
                    + max(0, (roll - 0.72) / 0.28) ** 2 * 18
                ) * intensity
            else:
                stance = False
                v = (u - duty) / (1 - duty)
                # Cubic swing travels forward, matching the belt velocity at lift-off and contact.
                h = v * v * (3 - 2 * v)
                base[2] += distance * (-duty * 0.5 + h - (1 - duty) * v)
                base[1] += g.lift * (np.sin(np.pi * v) ** 2) * intensity
                pitch = (18 * (1 - h) - 12 * h) * intensity
        else:
            for step in plan.steps:
                phase = t
                if plan.periodic and step.start < 0 and t >= 1 + step.start:
                    phase = t - 1
                if step.side != label or phase <= step.start:
                    continue
                u = min(1, (phase - step.start) / (step.end - step.start))
                h = u * u * (3 - 2 * u)
                base += np.array(step.offset) * h * intensity
                if u < 1:
                    stance = False
                    base[1] += step.lift * np.sin(np.pi * u) ** 2 * intensity
        rot = rotation(pitch, 0, 0)
        # Roll around the lowest sole point. In stance this point remains fixed relative to the belt.
        pivot = np.array([0.0, -6.0, 15.5 if pitch >= 0 else -7.5])
        ankle = base + np.array([0.0, 0.0, pivot[2]]) - rot @ pivot
        result[label] = (ankle, rot, stance, pivot)
    return result
