"""Camera-aware staging of task-space targets, followed by the original organic IK."""

import numpy as np
from ..model import weapon_tip
from ..motion.curves import rotation, Curve
from ..motion.solver import Performer, choreography_time
from .plan import PROFILES
from .refinement import choose_gesture
from ..motion.constraints import solve_chain
from ..motion.mechanics import clear_cross_body


def actor_time(phase, base):
    """Invert the monotone V3 upper-body anticipation warp at authored key poses."""
    if phase <= 0 or phase >= 1 or base.controls.anticipation == 1:
        return phase
    lo, hi = 0.0, 1.0
    for _ in range(28):
        mid = (lo + hi) / 2
        if choreography_time(mid, base.controls.anticipation) < phase:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def enhance(r, plan, size, yaw, amp):
    base = plan.base
    k = plan.art.pose * PROFILES[plan.art.profile][0]
    if not k:
        return base
    actor = Performer(r.d, r.model.rig, base, amp)
    angle = np.radians(yaw)
    screen = np.array([np.cos(angle), 0, -np.sin(angle)])
    # Compare candidate gestures in sprite pixels. Penalize large departures from authored direction.
    px = min(size) / 216
    beats = []
    for b in base.beats:
        world = actor.sample(actor_time(b.t, base)).world
        chest = world["chest"]
        chest_r = chest[:3, :3]
        style = plan.art.expression
        force = float(
            np.clip(
                0.16
                + abs(b.support) * 0.55
                + b.impact * plan.art.impact * 0.55
                + abs(b.torso[1]) * 0.008,
                0,
                1,
            )
        )
        lean = {
            "Elegant": -8,
            "Fatigued": 13,
            "Fearful": -10,
            "Confident": -6,
            "Powerful": 6,
        }.get(style, 0)
        root = np.array(b.root, dtype=float)
        root[1] -= k * force * (5 if style == "Powerful" else 2)
        torso = np.array(b.torso) * (1 + k * np.array([0.18, 0.20, 0.25]) * force) + [
            lean * k,
            0,
            -2 * k * b.support,
        ]
        gaze = np.array(b.gaze) * (1 + 0.24 * k) + [
            k * (10 if style == "Fatigued" else -0.4 * lean),
            0,
            -k * b.support * 3,
        ]
        accent = next((a for a in plan.art.accents if a.phase == b.phase), None)
        if accent:
            torso[0] += accent.lean * k
            gaze[0] += accent.gaze * k
        update = dict(root=root, torso=torso, gaze=gaze)
        for side, field in (("L", "left"), ("R", "right")):
            hand = world[side + "hand"][:3, 3]
            relative = hand - chest[:3, 3]
            sign = 1 if relative @ screen >= 0 else -1
            target = np.array(getattr(b, field), dtype=float)
            gap = max(0, 0.095 * min(size) - abs(relative @ screen) * px)
            target += chest_r.T @ screen * sign * (gap / px + 4 * force) * k
            target[1] += (
                k
                * ({"Elegant": 9, "Fatigued": -7, "Fearful": 10}.get(style, 0))
                * (1 if side == "L" else 0.65)
            )
            if accent:
                target += (
                    (target - np.array(getattr(base.beats[0], field)))
                    * (accent.gesture - 1)
                    * k
                )
            # Rank small camera-specific changes using reachable IK endpoints,
            # not the unconstrained target alone.
            side_sign = -1 if side == "L" else 1
            arm_start = world[side + "arm"][:3, 3]
            pole = chest_r @ np.array([side_sign * 0.85, -0.4, -0.75])

            def reachable(candidate):
                local = clear_cross_body(candidate, side_sign, r.d.breadth)
                _, elbow, hand = solve_chain(
                    arm_start, chest_r,
                    r.model.rig[side + "elbow"][1],
                    r.model.rig[side + "hand"][1],
                    arm_start + chest_r @ local, pole, *base.limits.elbow,
                )
                return elbow[:3, 3], hand

            other = "R" if side == "L" else "L"
            update[field] = choose_gesture(
                np.clip(target, -150, 150), chest, screen,
                world[other + "hand"][:3, 3], world["head"][:3, 3],
                reachable, k * force, px,
            )
        wrist = np.array(b.wrist, dtype=float)
        if force > 0.2:
            hand = world["Rhand"][:3, 3]
            tip = np.array(weapon_tip(r.d))

            def merit(delta):
                ray = rotation(*(wrist + delta)) @ tip
                relative = hand - chest[:3, 3] + np.linspace(0, 1, 5)[:, None] * ray
                marks = np.rint(
                    np.column_stack((relative @ screen, relative[:, 1])) * px
                )
                exposed = (np.abs(marks[:, 0]) > max(2, round(13 * px))) | (
                    np.abs(marks[:, 1]) > round(19 * px)
                )
                reach = abs(marks[-1, 0])
                length = np.linalg.norm(marks[-1] - marks[0])
                return (
                    min(reach, 0.26 * min(size))
                    + 0.6 * length
                    + 2 * px * exposed.sum()
                    - 0.055 * px * np.linalg.norm(delta)
                )

            options = [
                np.array([0, y, z]) * k * force
                for y in (-35, 0, 35)
                for z in (-18, 0, 18)
            ]
            wrist += max(options, key=merit)
        update["wrist"] = wrist
        beats.append(
            b.model_copy(
                update={
                    key: tuple(np.clip(val, -150, 150)) for key, val in update.items()
                }
            )
        )
    if base.periodic:
        beats[-1] = beats[0].model_copy(update={"t": 1, "phase": beats[-1].phase})
    # The eyes precede the pelvis while the counterbalancing hand arrives later.
    # Preserve planted legs, endpoint poses and the lead-hand impact target.
    if plan.art.timing and len(beats) > 2:
        times = [b.t for b in beats]
        channels = Curve(
            times,
            [list(b.gaze) + list(b.left) for b in beats],
            [b.tension for b in beats],
            base.periodic,
        )
        delay = 0.035 * plan.art.timing * k
        for i in range(1, len(beats) - 1):
            b = beats[i]
            beats[i] = b.model_copy(
                update={
                    "gaze": tuple(
                        np.clip(channels(min(1, b.t + delay))[:3], -150, 150)
                    ),
                    "left": tuple(
                        np.clip(channels(max(0, b.t - delay))[3:], -150, 150)
                    ),
                }
            )
    return base.model_copy(update={"beats": beats})


def _clock_slopes(x, y, periodic):
    """Shape-preserving cubic derivatives; zero speed on authored holds."""
    width = np.diff(x)
    secant = np.diff(y) / width
    slopes = np.zeros(len(x))

    def join(a, b, ha, hb):
        if a <= 0 or b <= 0:
            return 0.0
        wa, wb = 2 * hb + ha, hb + 2 * ha
        return (wa + wb) / (wa / a + wb / b)

    for i in range(1, len(x) - 1):
        slopes[i] = join(secant[i - 1], secant[i], width[i - 1], width[i])
    if periodic:
        slopes[0] = slopes[-1] = join(
            secant[-1], secant[0], width[-1], width[0]
        )
    else:
        slopes[0], slopes[-1] = secant[0], secant[-1]
    return slopes


class Clock:
    """Allocate time to transitions and holds. Coordinates on the right remain score phases."""

    def __init__(self, base, art):
        k = art.timing * PROFILES[art.profile][1]
        self.base = base
        self.art = art
        x = [0.0]
        y = [0.0]
        self.stepped = []
        for a, b in zip(base.beats, base.beats[1:]):
            target = actor_time(b.t, base)
            dt = target - y[-1]
            factor = 1 + k * (
                0.32
                if b.phase in ("wind-up", "gather", "compress")
                else -0.52 * art.impact
                if b.impact
                else 0.11
                if b.phase in ("recoil", "recover", "settle")
                else 0
            )
            self.stepped.append(
                b.phase
                in ("wind-up", "gather", "suspend", "brace", "compress", "settle")
            )
            x.append(x[-1] + dt * factor)
            y.append(target)
            hold = (
                0.086 * b.impact * art.impact
                if b.impact
                else 0.053
                if b.phase in ("wind-up", "suspend")
                else 0
            ) * k
            if hold and b.t < 1:
                self.stepped.append(False)
                x.append(x[-1] + hold)
                y.append(target)
        self.x = np.array(x) / x[-1]
        self.y = y
        self.slopes = _clock_slopes(self.x, self.y, base.periodic)

    def __call__(self, t):
        t = t % 1 if self.base.periodic else np.clip(t, 0, 1)
        if not self.art.timing:
            return float(t)
        segment = min(
            len(self.stepped) - 1, max(0, np.searchsorted(self.x, t, side="right") - 1)
        )
        if t < 1 and (
            self.art.exposure == "twos"
            or self.art.exposure == "mixed"
            and (self.art.profile == "Retro" or self.stepped[segment])
        ):
            n = max(2, round(self.base.duration * 12))
            start = (
                self.x[segment]
                if self.art.exposure == "mixed" and self.art.profile != "Retro"
                else 0
            )
            t = start + np.floor((t - start) * n + 1e-9) / n
        # Exposure quantization can move t to an earlier segment.
        i = min(
            len(self.x) - 2, max(0, np.searchsorted(self.x, t, side="right") - 1)
        )
        dt = self.x[i + 1] - self.x[i]
        u = np.clip((t - self.x[i]) / dt, 0, 1)
        a, b = self.y[i], self.y[i + 1]
        value = (
            ((2 * u - 3) * u * u + 1) * a
            + ((u - 2) * u + 1) * u * dt * self.slopes[i]
            + (3 - 2 * u) * u * u * b
            + (u - 1) * u * u * dt * self.slopes[i + 1]
        )
        # Suppress tiny floating-point excursions, including constant hold segments.
        return float(np.clip(value, a, b))
