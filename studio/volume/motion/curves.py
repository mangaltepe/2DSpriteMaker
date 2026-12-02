"""Nonuniform cubic Hermite channels and hemisphere-aligned unit quaternion curves."""

import numpy as np
from ..rig import orientation


class Curve:
    def __init__(self, times, values, tension, periodic=False):
        self.t = np.asarray(times)
        self.v = np.asarray(values, dtype=float)
        self.dv = np.zeros_like(self.v)
        self.dv[1:-1] = (self.v[2:] - self.v[:-2]) / (self.t[2:] - self.t[:-2])[:, None]
        if periodic and len(self.t) > 2:
            self.dv[0] = self.dv[-1] = (self.v[1] - self.v[-2]) / (
                1 + self.t[1] - self.t[-2]
            )
        self.dv *= 1 - np.asarray(tension)[:, None]

    def __call__(self, t):
        i = min(max(self.t.searchsorted(t, side="right") - 1, 0), len(self.t) - 2)
        dt = self.t[i + 1] - self.t[i]
        u = np.clip((t - self.t[i]) / dt, 0, 1)
        return (
            ((2 * u - 3) * u * u + 1) * self.v[i]
            + ((u - 2) * u + 1) * u * dt * self.dv[i]
            + (3 - 2 * u) * u * u * self.v[i + 1]
            + (u - 1) * u * u * dt * self.dv[i + 1]
        )


class RotationCurve(Curve):
    def __init__(self, times, angles, tension, periodic):
        q = [orientation(*v) for v in angles]
        for i in range(1, len(q)):
            if q[i - 1] @ q[i] < 0:
                q[i] = -q[i]
        super().__init__(times, q, tension, periodic)
        if periodic and len(q) > 2 and q[0] @ q[-1] < 0:
            # A full turn closes with the opposite quaternion on its double cover.
            self.dv[0] = (q[1] + q[-2]) / (1 + times[1] - times[-2]) * (1 - tension[0])
            self.dv[-1] = -self.dv[0]

    def __call__(self, t):
        q = super().__call__(t)
        return q / max(np.linalg.norm(q), 1e-8)


def transform(rotation=None, position=(0, 0, 0)):
    m = np.eye(4)
    if rotation is not None:
        m[:3, :3] = rotation
    m[:3, 3] = position
    return m


def rotation(x=0, y=0, z=0):
    x, y, z = np.radians([x, y, z])
    a, b, c = np.cos([x, y, z])
    i, j, k = np.sin([x, y, z])
    return np.array(
        [
            [b * c + j * i * k, -b * k + j * i * c, j * a],
            [a * k, a * c, -i],
            [-j * c + b * i * k, j * k + b * i * c, b * a],
        ]
    )


def unit(v):
    return v / max(1e-10, np.linalg.norm(v))


def aim(old, new):
    """Shortest rotation between unit axes; preserve the twist inherited from the parent."""
    a, b = unit(old), unit(new)
    v = np.cross(a, b)
    c = np.clip(a @ b, -1, 1)
    if c < -0.99999:
        v = unit(np.cross(a, [1, 0, 0] if abs(a[0]) < 0.8 else [0, 1, 0]))
        return 2 * np.outer(v, v) - np.eye(3)
    skew = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + skew + skew @ skew / (1 + c)
