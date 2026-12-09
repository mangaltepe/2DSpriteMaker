"""Continuous foot roll and deterministic damped secondary motion."""

import numpy as np


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def gait_pitch(u, duty):
    """Heel-to-toe roll with zero angular speed at contact and pivot changes."""
    if u < duty:
        roll = u / duty
        return -12 * (1 - smoothstep(roll / 0.2)) + 18 * smoothstep(
            (roll - 0.72) / 0.28
        )
    swing = (u - duty) / (1 - duty)
    if swing < 0.5:
        return 18 * (1 - smoothstep(2 * swing))
    return -12 * smoothstep(2 * swing - 1)


def bake_springs(force, omega, dt, periodic):
    """Solve the periodic fixed point of the discrete damped oscillator exactly.

    The state is [displacement, velocity] for each independent channel.
    One-shots start at rest; loops start on the unique steady-state orbit.
    """
    force = np.asarray(force, dtype=float)
    omega = np.asarray(omega, dtype=float)
    n, channels = force.shape
    decay = 1 - dt * 1.55 * omega
    stiffness = omega * omega
    matrix = np.empty((channels, 2, 2))
    matrix[:, 0, 0] = 1 - dt * dt * stiffness
    matrix[:, 0, 1] = dt * decay
    matrix[:, 1, 0] = -dt * stiffness
    matrix[:, 1, 1] = decay
    drive = -0.44 * dt * force[:, :, None] * np.array([dt, 1.0])

    def step(state, i):
        return (matrix @ state[..., None])[..., 0] + drive[i]

    state = np.zeros((channels, 2))
    if periodic:
        for i in range(n):
            state = step(state, i)
        cycle = np.linalg.matrix_power(matrix, n)
        state = np.linalg.solve(np.eye(2) - cycle, state[..., None])[..., 0]
    output = np.empty((n + 1, channels, 2))
    output[0] = state
    for i in range(n):
        state = step(state, i)
        output[i + 1] = state
    return output[:, :, 0], output[:, :, 1]


def sample_springs(values, rates, t, duration):
    """C1 Hermite sampling of baked positions and physical velocities."""
    n = len(values) - 1
    idx = np.clip(t, 0.0, 1.0) * n
    i = min(int(idx), n - 1)
    u = idx - i
    dt = duration / n
    return (
        ((2 * u - 3) * u * u + 1) * values[i]
        + ((u - 2) * u + 1) * u * dt * rates[i]
        + (3 - 2 * u) * u * u * values[i + 1]
        + (u - 1) * u * u * dt * rates[i + 1]
    )
