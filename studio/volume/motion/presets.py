"""Authored task-space poses shared by the offline and AI directors."""

from .plan import Beat, Choreography, Controls, Gait, Step

ALIASES = {
    "Idle": "Idle breathing",
    "Walk": "Relaxed walk",
    "Attack": "Sword slash",
    "Cast spell": "Spell casting",
    "Defend": "Shield defense",
    "Hurt": "Hit reaction",
}
PRESETS = [
    "Idle breathing",
    "Relaxed walk",
    "Confident walk",
    "Heavy armored walk",
    "Run",
    "Sprint",
    "Jump",
    "Landing",
    "Sword slash",
    "Heavy sword attack",
    "Spell preparation",
    "Spell casting",
    "Shield defense",
    "Dodge",
    "Hit reaction",
    "Death",
]


def make_plan(action, dna, controls=None):
    name = ALIASES.get(action, action)
    if name not in PRESETS:
        raise ValueError("A custom motion needs a directed score")
    c = controls or Controls()

    def beat(t, phase, **changes):
        return Beat(t=t, phase=phase, **changes)

    rest = beat(0, "settle")
    end = beat(1, "recover")
    gait = None
    steps = []
    cycle = False
    duration = 1
    if name == "Idle breathing":
        cycle = True
        duration = 3
        beats = [
            rest,
            beat(
                0.38,
                "inhale",
                root=(1, -3, 0),
                support=0.22,
                torso=(-1, 4, -2),
                gaze=(-4, 9, 0),
                right=(9, -35, 13),
                left=(-9, -32, 15),
            ),
            beat(
                0.58,
                "suspension",
                root=(1, -3, 0),
                support=0.28,
                torso=(-2, 3, -2),
                gaze=(-3, 6, 1),
            ),
            beat(0.83, "exhale", root=(-1, -6, 1), support=-0.18, torso=(6, -3, 2)),
            end,
        ]
    elif name in PRESETS[1:6]:
        distance, stance, lift, swing, lean, drop, duration = {
            "Relaxed walk": (57, 0.63, 13, 20, 6, 6, 1.14),
            "Confident walk": (72, 0.58, 17, 26, -1, 6, 1.05),
            "Heavy armored walk": (56, 0.69, 10, 15, 12, 10, 1.38),
            "Run": (88, 0.43, 23, 32, 16, 10, 0.82),
            "Sprint": (110, 0.34, 35, 42, 26, 14, 0.65),
        }[name]
        gait = Gait(distance=distance, stance=stance, lift=lift, arm_swing=swing)
        cycle = True
        beats = []
        for half, s in [(0, -1), (0.5, 1)]:
            for t, phase, height, weight, turn in [
                (0, "contact", -drop, 0.28, 1),
                (0.105, "down", -drop - 5, 0.9, 0.65),
                (0.258, "passing", -drop + 1, 1, -0.25),
                (0.40, "up", -drop + 4, 0.62, -0.84),
            ]:
                beats.append(
                    beat(
                        half + t,
                        phase,
                        root=(0, height, 1.8 * weight),
                        support=s * weight,
                        torso=(lean + 3 * weight, s * turn * 15, -s * weight * 4),
                        gaze=(-lean * 0.36, -s * turn * 6, s * weight * 2),
                        right=(9, -32, 10),
                        left=(-9, -33, 12),
                    )
                )
        beats.append(beats[0].model_copy(update={"t": 1, "phase": "contact"}))
    elif name in ("Sword slash", "Heavy sword attack"):
        heavy = name.startswith("Heavy")
        duration = 1.45 if heavy else 0.9
        prep = 0.40 if heavy else 0.26
        strike = prep + 0.17
        beats = [
            rest,
            beat(
                prep,
                "wind-up",
                root=(-6, -17, -9),
                support=-0.9,
                torso=(-9, -53, -13),
                gaze=(2, 24, 4),
                right=(27, 19, 1),
                left=(-8, -16, 28),
                wrist=(10, 32, -44),
            ),
            beat(
                strike,
                "impact",
                root=(6, -18, 14),
                support=0.8,
                torso=(24, 41, 14),
                gaze=(-12, -20, -7),
                right=(-3, 1, 44),
                left=(-18, -27, 0),
                wrist=(20, 54, 89),
                impact=1,
                tension=0.25,
            ),
            beat(
                strike + 0.105,
                "carry",
                root=(8, -20, 17),
                support=0.96,
                torso=(32, 58, 19),
                gaze=(-14, -29, -7),
                right=(-25, -15, 31),
                left=(-21, -25, -4),
                wrist=(14, 66, 137),
            ),
            beat(
                0.86,
                "recoil",
                root=(2, -10, 6),
                support=0.3,
                torso=(10, 15, 6),
                right=(-1, -30, 23),
                wrist=(24, 12, 26),
            ),
            end,
        ]
        steps = [
            Step(
                side="R",
                start=0.06,
                end=strike - 0.04,
                offset=(5, 0, 18 if heavy else 13),
                lift=9,
            ),
            Step(
                side="R",
                start=0.79,
                end=0.99,
                offset=(-5, 0, -18 if heavy else -13),
                lift=6,
            ),
        ]
    elif name in ("Spell preparation", "Spell casting"):
        cast = name.endswith("casting")
        duration = 1.7 if cast else 2.1
        beats = [
            rest,
            beat(
                0.24,
                "gather",
                root=(-3, -12, -3),
                support=-0.6,
                torso=(17, -17, -6),
                gaze=(16, 0, 0),
                right=(12, -19, 23),
                left=(-9, -20, 25),
                wrist=(-12, 0, -26),
            ),
            beat(
                0.54,
                "suspend",
                root=(-4, -4, -4),
                support=-0.65,
                torso=(-10, -29, -7),
                gaze=(-13, 15, -4),
                right=(13, 15, 19),
                left=(-16, 8, 23),
                wrist=(-30, 0, -40),
                tension=0.75,
            ),
            beat(
                0.69,
                "release" if cast else "focus",
                root=(2, -13, 6) if cast else (-4, -4, -4),
                support=0.64 if cast else -0.5,
                torso=(19, 25, 4) if cast else (-8, -26, -5),
                right=(6, 1, 40) if cast else (12, 17, 18),
                left=(-19, -6, 30),
                wrist=(48, 0, 22) if cast else (-30, 0, -38),
                impact=0.7 if cast else 0,
            ),
            beat(
                0.83,
                "drift",
                root=(1, -8, 3),
                torso=(9, 12, 4),
                right=(18, -15, 22),
                left=(-11, -24, 24),
            ),
            end,
        ]
    elif name in ("Jump", "Landing"):
        duration = 1.05
        crouch = dict(
            root=(0, -27, 7),
            torso=(29, 2, 0),
            right=(12, -26, -12),
            left=(-12, -26, -12),
        )
        air = dict(
            root=(0, 25, 0), torso=(-8, 9, 0), right=(16, 10, 15), left=(-20, 7, 17)
        )
        if name == "Jump":
            beats = [
                rest,
                beat(0.20, "compress", **crouch),
                beat(0.43, "apex", **air),
                beat(0.70, "touch", root=(0, -9, 4), torso=(12, 0, 0), impact=0.6),
                beat(0.80, "absorb", **crouch),
                end,
            ]
            steps = [
                Step(side=s, start=0.21, end=0.71, offset=(0, 0, 0), lift=44)
                for s in "LR"
            ]
        else:
            beats = [
                beat(
                    0,
                    "descend",
                    root=(0, 10, 0),
                    right=(15, -8, 19),
                    left=(-18, -8, 19),
                ),
                beat(0.20, "touch", root=(0, -8, 1), impact=1),
                beat(0.34, "absorb", **crouch),
                beat(0.60, "rebound", root=(1, -11, 4), torso=(14, -4, 3)),
                end,
            ]
            steps = [Step(side=s, start=-0.24, end=0.20, lift=23) for s in "LR"]
    elif name == "Shield defense":
        duration = 1.25
        brace = dict(
            root=(-5, -18, 4),
            support=-0.75,
            torso=(17, -31, -8),
            gaze=(-8, 18, 2),
            left=(0, -8, 32),
            right=(15, -22, 0),
            wrist=(-15, 0, -32),
        )
        beats = [
            rest,
            beat(0.22, "raise", **brace, tension=1),
            beat(0.48, "brace", **brace, tension=1),
            beat(
                0.56,
                "block",
                **(brace | {"root": (-7, -23, -3), "torso": (2, -40, -12)}),
                impact=0.95,
            ),
            beat(0.77, "press", **brace),
            end,
        ]
    elif name == "Dodge":
        duration = 0.76
        beats = [
            rest,
            beat(0.19, "load", root=(-7, -22, 0), support=-1, torso=(18, 15, -17)),
            beat(
                0.47,
                "evade",
                root=(18, -30, 3),
                support=0.6,
                torso=(35, -37, -30),
                right=(8, -15, 23),
                left=(-22, -23, -5),
            ),
            beat(
                0.69,
                "catch",
                root=(16, -21, 4),
                support=1,
                torso=(9, -20, 17),
                impact=0.5,
            ),
            end,
        ]
        steps = [
            Step(side="R", start=0.18, end=0.6, offset=(21, 0, 5), lift=12),
            Step(side="R", start=0.75, end=1, offset=(-21, 0, -5), lift=8),
        ]
    elif name == "Hit reaction":
        duration = 0.72
        beats = [
            rest,
            beat(
                0.14,
                "impact",
                root=(-5, -9, -8),
                support=-0.8,
                torso=(-29, 29, 14),
                gaze=(-23, 24, 12),
                right=(24, -9, 20),
                impact=1,
            ),
            beat(
                0.36,
                "stagger",
                root=(-8, -19, -12),
                support=-1,
                torso=(-11, 41, 22),
                left=(-21, -16, -4),
            ),
            beat(0.68, "catch", root=(-4, -13, -5), torso=(17, 12, 8)),
            end,
        ]
    else:
        duration = 1.8
        beats = [
            rest,
            beat(0.2, "recoil", root=(-4, -14, -6), torso=(-18, 24, 12), impact=0.5),
            beat(0.52, "kneel", root=(-7, -47, 6), torso=(28, 17, 15)),
            beat(
                0.78,
                "collapse",
                root=(-9, -60, 15),
                torso=(77, 18, 24),
                right=(14, -18, 26),
            ),
            beat(
                1,
                "settle",
                root=(-9, -61, 15),
                torso=(82, 18, 24),
                right=(14, -18, 26),
                tension=1,
            ),
        ]
    return Choreography(
        action=action,
        beats=beats,
        steps=steps,
        gait=gait,
        controls=c,
        periodic=cycle,
        duration=duration,
    )
