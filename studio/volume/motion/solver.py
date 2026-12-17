"""Compile a score once. Sampling is random-access and independent of playback FPS."""

from dataclasses import dataclass
import numpy as np
from .curves import Curve, RotationCurve, rotation, transform
from .constraints import feet, solve_chain
from ..rig import quaternion_matrix


MASS_FRACTIONS = {
    "root": 0.28,
    "chest": 0.25,
    "head": 0.10,
    "Lhip": 0.08,
    "Rhip": 0.08,
    "Lknee": 0.05,
    "Rknee": 0.05,
    "Lelbow": 0.04,
    "Relbow": 0.04,
    "Lhand": 0.015,
    "Rhand": 0.015,
}


def centre_of_mass(positions):
    return sum(positions[joint] * weight for joint, weight in MASS_FRACTIONS.items())


@dataclass
class Pose:
    world: dict
    contacts: dict
    com: np.ndarray
    spring: np.ndarray
    phase: str
    travel: float


def choreography_time(t, anticipation):
    return t - (anticipation - 1) * 0.20 * np.sin(np.pi * t) ** 2


class Performer:
    def __init__(self, dna, rig, plan, intensity):
        self.d = dna
        self.rig = rig
        self.plan = plan
        self.amp = intensity
        self.person = plan.controls.personality
        if self.person == "Natural":
            self.person = (
                getattr(dna, "movement", None)
                or {"arcanist": "Tired", "sentinel": "Heavy", "scout": "Agile"}[
                    dna.build
                ]
            )
        self.mass = plan.controls.weight * {
            "Heavy": 1.18,
            "Agile": 0.82,
            "Tired": 1.06,
        }.get(self.person, 1)
        self.travel_scale = {
            "Heavy": 0.88,
            "Tired": 0.80,
            "Agile": 1.05,
            "Alert": 1.03,
        }.get(self.person, 1)
        lengths = [np.linalg.norm(rig["L" + j][1]) for j in ("knee", "foot")]
        a, b = lengths
        self.max_leg, self.min_leg = np.sqrt(
            a * a + b * b + 2 * a * b * np.cos(np.radians(plan.limits.knee))
        )
        self.times = [b.t for b in plan.beats]
        ten = [b.tension for b in plan.beats]
        self.curve = Curve(
            self.times,
            [
                list(b.root)
                + [b.support]
                + list(b.torso)
                + list(b.gaze)
                + list(b.right)
                + list(b.left)
                for b in plan.beats
            ],
            ten,
            plan.periodic,
        )
        offsets = {"root": 0, "torso": 4, "gaze": 7, "right": 10, "left": 13}
        for i, beat in enumerate(plan.beats):
            if beat.tangents:
                for key, derivative in beat.tangents.model_dump(
                    exclude_none=True
                ).items():
                    start = offsets[key]
                    self.curve.dv[i, start : start + 3] = derivative
        self.wrist = RotationCurve(
            self.times,
            [np.array(b.wrist) * intensity for b in plan.beats],
            ten,
            plan.periodic,
        )
        self.springs = self.bake_secondary()
        self.custom_springs = self.bake_custom_secondary()

    def time(self, t):
        return t % 1 if self.plan.periodic else np.clip(t, 0, 1)

    def score_time(self, t):
        return choreography_time(t, self.plan.controls.anticipation)

    def channels(self, t):
        t = self.time(t)
        warped = self.score_time(t)
        v = self.curve(warped)
        v[:3] *= self.amp
        v[3:10] *= self.amp
        v[0] += v[3] * 4.5
        v[1] -= (self.mass - 1) * 7
        v[4] += {"Tired": 14, "Heavy": 4, "Confident": -6, "Alert": 11, "Agile": 8}.get(
            self.person, 0
        )
        v[4:7] = np.clip(v[4:7], [-60, -110, -55], [90, 110, 55])
        v[7] += {"Tired": 13, "Alert": -9, "Confident": -5}.get(self.person, 0)
        v[10:13] = [8, -37, 10] + (v[10:13] - [8, -37, 10]) * self.amp
        v[13:16] = [-8, -35, 12] + (v[13:16] - [-8, -35, 12]) * self.amp
        if self.plan.gait:
            stride = self.plan.gait.arm_swing * self.travel_scale * self.amp
            wave = np.cos(2 * np.pi * t)
            v[12] += stride * wave * (0.34 if self.d.weapon == "staff" else 1)
            if self.d.weapon == "staff":
                v[10] += 7
                v[11] -= 0.42 * v[1]
            v[15] -= stride * wave * 0.91
            v[11] += max(0, wave) ** 2 * stride * 0.48
            v[14] += max(0, -wave) ** 2 * stride * 0.53
            if self.person == "Alert":
                v[11] += 9
                v[14] += 13
        if self.plan.controls.momentum:
            # Estimate authored root acceleration in physical time, before IK.
            h = min(0.015, 0.1/self.plan.duration)
            a,b = self.time(t-h),self.time(t+h)
            if self.plan.periodic or (t>=h and t<=1-h):
                p0=self.curve(self.score_time(a))[:3].copy()
                p1=self.curve(warped)[:3].copy()
                p2=self.curve(self.score_time(b))[:3].copy()
                acc=(p2-2*p1+p0)*self.amp/(h*self.plan.duration)**2
                gain=self.plan.controls.momentum*self.mass
                v[4]+=np.clip(-acc[2]*0.012*gain,-12,12)
                v[6]+=np.clip(acc[0]*0.012*gain,-12,12)
                v[4:7]=np.clip(v[4:7],[-60,-110,-55],[90,110,55])
        if self.plan.controls.adaptive_reach:
            for side,start in (("R",10),("L",13)):
                reach=sum(np.linalg.norm(self.rig[side+j][1]) for j in ("elbow","hand"))
                target=v[start:start+3]
                length=np.linalg.norm(target)
                if length>1e-9:
                    cap=0.94*reach
                    target*=1-self.plan.controls.adaptive_reach*(1-min(1,cap/length))
        return v

    def bake_secondary(self):
        # Fixed physical clock. Replay a cyclic drive until the damped transient has settled.
        n = max(48, round(self.plan.duration * 96))
        dt = self.plan.duration / n
        drive = []
        for t in np.arange(n + 1) / n:
            # Sample the constrained body without accessory offsets to avoid a feedback loop.
            world = self._pose(self.time(t), np.zeros(8)).world
            hanger = (world["chest"] @ [0, 23, -8, 1])[:3]
            head = (world["head"] @ [0, 15, 5, 1])[:3]
            grip = (world["Rhand"] @ [2, 15, 3, 1])[:3]
            lower = world["root"][:3, 3]
            sleeve = world["Lelbow"][:3, 3]
            drive.append(
                [
                    hanger[2],
                    hanger[0],
                    hanger[1],
                    grip[1] + 0.45 * grip[2],
                    head[2] + 0.35 * head[0],
                    lower[2] + 0.5 * lower[0],
                    sleeve[2] + 0.4 * sleeve[0],
                    head[1],
                ]
            )
        drive = np.asarray(drive)
        vel = np.diff(drive, axis=0) / dt
        prev = (
            np.roll(vel, 1, axis=0)
            if self.plan.periodic
            else np.vstack((vel[:1], vel[:-1]))
        )
        force = np.clip((vel - prev) / dt, -1400, 1400)
        w = np.array([10.0, 8.0, 14.0, 17.0, 16.0, 9.0, 12.0, 19.0]) / np.sqrt(
            self.mass
        )
        displacement = np.zeros(8)
        speed = np.zeros(8)
        output = np.zeros((n + 1, 8))
        repeats = (
            max(2, int(np.ceil(4 / self.plan.duration))) if self.plan.periodic else 1
        )
        for _ in range(repeats):
            output[0] = displacement
            for i in range(n):
                speed += dt * (
                    -force[i] * 0.44 - w * w * displacement - 1.55 * w * speed
                )
                displacement += dt * speed
                output[i + 1] = displacement
        if self.plan.periodic:
            output[-1] = output[0]
        output *= self.plan.controls.secondary
        if self.plan.spring_start is not None:
            u=np.linspace(0,1,n+1)[:,None]
            output += (1-u)**2*(np.asarray(self.plan.spring_start)-output[0])
        if self.plan.spring_end is not None:
            u=np.linspace(0,1,n+1)[:,None]
            output += u**2*(np.asarray(self.plan.spring_end)-output[-1])
        return output

    def bake_custom_secondary(self):
        nodes = [j for j in getattr(self.d,"joints",()) if j.secondary]
        if not nodes:
            return {}
        n = max(48, round(self.plan.duration * 120))
        dt = self.plan.duration/n
        sources = {self.d.role(j.secondary.source) for j in nodes}
        positions = {key:[] for key in sources}
        for t in np.linspace(0,1,n+1):
            world = self._pose(self.time(t),np.zeros(8)).world
            for key in sources:
                positions[key].append(world[key][:3,3].copy())
        result={}
        for j in nodes:
            cfg=j.secondary
            p=np.asarray(positions[self.d.role(cfg.source)])[:, "xyz".index(cfg.drive_axis)]
            velocity=np.gradient(p,dt)
            drive=np.clip(-velocity*cfg.gain,-cfg.limit,cfg.limit)
            omega=2*np.pi*cfg.frequency
            x=vel=0.0
            values=np.zeros(n+1)
            for _ in range(6 if self.plan.periodic else 1):
                for i,target in enumerate(drive):
                    # Stable implicit Euler integration of damped oscillator.
                    vel=(vel+dt*omega**2*(target-x))/(1+2*cfg.damping*omega*dt+omega**2*dt**2)
                    x=np.clip(x+dt*vel,-cfg.limit,cfg.limit)
                    values[i]=x
            if self.plan.periodic:
                values-=np.linspace(0,values[-1]-values[0],n+1)
                values=np.clip(values,-cfg.limit,cfg.limit)
            result[j.id]=values
        return result

    def sample(self, t):
        t = self.time(t)
        idx = t * (len(self.springs) - 1)
        i = min(int(idx), len(self.springs) - 2)
        spring = self.springs[i] + (self.springs[i + 1] - self.springs[i]) * (idx - i)
        pose = self._pose(t, spring)
        if self.custom_springs:
            self.d.extend_pose(pose.world,self.rig,secondary_angles={k:float(np.interp(t,np.linspace(0,1,len(v)),v)) for k,v in self.custom_springs.items()})
        return pose

    def _pose(self, t, spring):
        v = self.channels(t)
        pos = v[:3] + self.rig["root"][1]
        pos[1] = max(pos[1], 20.0)
        ground = feet(self.plan, t, self.amp, self.d.breadth, self.travel_scale)
        control = self.plan.controls
        lag = self.channels(t - 0.045 * control.follow_through)
        pelvis = rotation(v[4] * 0.16, -v[5] * 0.34, v[6] * 0.32)
        # Project a mass estimate toward the stance region, then lower the hips if either leg would overextend.
        loads = []
        for ankle, rot, _, pivot in ground.values():
            clearance = (ankle + rot @ pivot)[1]
            h = np.clip(clearance / 5, 0, 1)
            loads.append(1 - h * h * (3 - 2 * h))
        left, right = [contact[0][0] for contact in ground.values()]
        est = pos[0] - 0.25 * v[6] + 0.06 * (v[10] + v[13])

        def correction(lo, hi):
            return np.clip(est, lo - 4, hi + 4) - est

        left_load, right_load = loads
        pos[0] += (
            0.53
            * control.grounding
            * (
                left_load * (1 - right_load) * correction(left, left)
                + right_load * (1 - left_load) * correction(right, right)
                + left_load
                * right_load
                * correction(min(left, right), max(left, right))
            )
        )
        if control.balance:
            # Shift toward loaded support in both horizontal axes before leg IK.
            weights=np.asarray(loads,dtype=float)
            if weights.sum()>1e-6:
                contacts=np.array([(ankle+rot@pivot)[[0,2]] for ankle,rot,_,pivot in ground.values()])
                center=np.average(contacts,axis=0,weights=weights)
                estimate=pos[[0,2]]+np.array([-0.25*v[6],0.25*v[4]])
                pos[[0,2]]+=np.clip(center-estimate,-6,6)*control.balance*0.5
        bottom, top = 0.0, np.inf
        for side, (target, _, planted, _) in ground.items():
            offset = pelvis @ self.rig[side + "hip"][1]
            delta = (pos + offset - target)[[0, 2]]
            horizontal = delta @ delta
            cap = np.sqrt(max(0, self.max_leg**2 - horizontal))
            top = min(top, target[1] + cap - offset[1])
            if planted and horizontal < self.min_leg**2:
                bottom = max(
                    bottom,
                    target[1] + np.sqrt(self.min_leg**2 - horizontal) - offset[1],
                )
        pos[1] = np.clip(pos[1], bottom, top)
        root = transform(pelvis, pos)
        world = {"root": root}

        def add(name, parent, offset, rot):
            world[name] = world[parent] @ transform(rot, offset)

        add("spine", "root", (0, 7, 0), rotation(v[4] * 0.34, v[5] * 0.39, v[6] * 0.38))
        add(
            "chest",
            "spine",
            (0, 24, 0),
            rotation(lag[4] * 0.48, lag[5] * 0.92, lag[6] * 0.55),
        )
        add(
            "neck",
            "chest",
            (0, 26, 0),
            rotation(-lag[4] * 0.40, -lag[5] * 0.42, -lag[6] * 0.44),
        )
        add("head", "neck", (0, 5, 0), rotation(*v[7:10]))
        add(
            "cloak",
            "chest",
            (0, 25, -8),
            rotation(6 + spring[0] * 0.65, spring[1] * 0.55, spring[2] * 0.18),
        )
        add(
            "capeTip",
            "cloak",
            (0, -32, -2),
            rotation(spring[0] * 0.95, spring[1] * 0.72, spring[2] * 0.32),
        )
        chest = world["chest"]
        for side, sign in [("L", -1), ("R", 1)]:

            def off(part):
                return np.asarray(self.rig[side + part][1])

            shoulder = v[10:13] if side == "R" else v[13:16]
            shrug = np.clip((shoulder[1] + 30) * 0.16, -3, 7)
            add(
                side + "clavicle",
                "chest",
                (sign * 8, 16, 0),
                rotation(-shrug, sign * shoulder[2] * 0.16, sign * shrug),
            )
            clav = world[side + "clavicle"]
            start = (clav @ [*(off("arm") - [sign * 8, 40, 0]), 1])[:3]
            # A torso cross-section keeps the lead hand in front on cross-body reaches.
            shoulder = shoulder.copy()
            across = max(
                0,
                1
                - abs(sign * 20 * self.d.breadth + shoulder[0]) / (16 * self.d.breadth),
            )
            if -39 < shoulder[1] < 10 and across:
                shoulder[2] = max(shoulder[2], 12 * np.sqrt(across))
            target = start + chest[:3, :3] @ shoulder
            pole = chest[:3, :3] @ np.array([sign * 0.85, -0.4, -0.75])
            if control.pole_stability:
                # Bias elbow bend toward the anatomical outward direction near full extension.
                outward=chest[:3,:3]@np.array([sign,0,-0.25])
                pole=(1-control.pole_stability)*pole+control.pole_stability*outward
            upper, lower, hand = solve_chain(
                start,
                chest[:3, :3],
                off("elbow"),
                off("hand"),
                target,
                pole,
                *self.plan.limits.elbow,
            )
            world[side + "arm"] = upper
            world[side + "elbow"] = lower
            wrist = (
                quaternion_matrix(self.wrist(self.score_time(t)))
                if side == "R"
                else chest[:3, :3] @ rotation(-7, sign * 8, 3)
            )
            world[side + "hand"] = transform(
                wrist @ rotation(spring[3] * 0.4, 0, 0), hand
            )
            ankle, footrot, _, _ = ground[side]
            start = (root @ [*off("hip"), 1])[:3]
            hip, knee, tip = solve_chain(
                start,
                pelvis,
                off("knee"),
                off("foot"),
                ankle,
                pelvis @ np.array([sign * 0.10, 0.0, 1.0]),
                *self.plan.limits.knee,
            )
            if ground[side][2] and np.linalg.norm(tip - ankle) > 0.25:
                raise ValueError("Foot placement exceeds the configured leg reach")
            world[side + "hip"] = hip
            world[side + "knee"] = knee
            world[side + "foot"] = transform(footrot, tip)
            add(side + "toe", side + "foot", (0, -6, 13), np.eye(3))
        if self.d.version == "character-dna/2":
            self.d.extend_pose(world, self.rig)
        com = centre_of_mass({j: m[:3, 3] for j, m in world.items()})
        phase = self.plan.beats[
            min(
                len(self.times) - 1,
                np.searchsorted(self.times, self.score_time(t), side="right") - 1,
            )
        ].phase
        return Pose(
            world,
            ground,
            com,
            spring,
            phase,
            t * self.plan.gait.distance * self.travel_scale * self.amp
            if self.plan.gait
            else (1-t)*self.plan.travel_start+t*self.plan.travel_end,
        )
