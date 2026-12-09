from functools import lru_cache
from time import perf_counter
import numpy as np
from PIL import Image
from .effects import Stage
from .pose import Clock, actor_time, enhance
from .plan import PROFILES, direct
from .refinement import contour_shade
from ..motion.solver import Performer

ORDER = ("shadow", "character", "emissive", "trail", "particles")


def composite(layers, names=ORDER):
    out = Image.new("RGBA", next(iter(layers.values())).size)
    for name in names:
        out.alpha_composite(layers[name])
    return out


class Scene:
    def __init__(self, renderer, plan, size, yaw, amp):
        self.renderer = renderer
        self.source = plan
        self.plan = direct(plan.base, plan.art)
        self.size = tuple(size)
        self.yaw = yaw
        self.amp = amp
        self.score = enhance(renderer, self.plan, size, yaw, amp)
        self.factors = PROFILES[plan.art.profile]
        self.clock = Clock(self.score, plan.art)
        self.actor = Performer(renderer.d, renderer.model.rig, self.score, amp)
        self.sample = lru_cache(192)(self.actor.sample)
        self.cues = []
        for cue in self.plan.art.events:
            if cue.event != "foot_contact":
                start = actor_time(cue.time, self.score)
                end = cue.time + cue.span
                stop = int(end) + actor_time(end % 1, self.score)
                cue = cue.model_copy(update={"time": start, "span": stop - start})
            self.cues.append(cue)
        self.horizontal = np.array(
            [np.cos(np.radians(yaw)), 0, -np.sin(np.radians(yaw))]
        )
        self.timings = {}

    def render(self, t, passes):
        self.phase = self.clock(t)
        self.pose = self.sample(self.phase)
        start = perf_counter()
        self.stage = Stage(self, self.phase)
        self.timings["simulation_ms"] = (perf_counter() - start) * 1000
        self.depth = None
        self.emissive = Image.new("RGBA", self.size)
        semantics = {} if passes is not None else None
        body = self.renderer.frame(
            self.score,
            self.phase,
            self.size,
            self.yaw,
            self.amp,
            surface=self,
            layer_maps=semantics,
        )
        start = perf_counter()
        layers = self.stage.draw(self.depth)
        self.timings["effects_ms"] = (perf_counter() - start) * 1000
        layers.update(character=body, emissive=self.emissive)
        if passes is not None:
            passes.update(layers)
            passes.update({"body-" + name: im for name, im in semantics.items()})
        return composite(layers)

    def deform(self, verts, normals):
        power = self.plan.art.deform * self.factors[2]
        if not power:
            return
        impact = max(
            (
                b.impact
                * max(0, 1 - abs(self.actor.score_time(self.phase) - b.t) / 0.12)
                for b in self.score.beats
            ),
            default=0,
        )
        head = self.pose.world["head"]
        brow = {
            "Fearful": 0.9,
            "Powerful": -0.65,
            "Fatigued": -1.2,
            "Elegant": 0.4,
        }.get(self.plan.art.expression, 0)
        for idx in self.renderer.eyes:
            local = self.renderer.verts[idx]
            delta = (0.4 + np.clip((6 - abs(local[:, 0])) / 5, 0, 1)) * brow * power
            verts[idx] += delta[:, None] * head[:3, 1]
        for joint, idx, flex, compliance in self.renderer.flex:
            m = self.pose.world[joint]
            local = (verts[idx] - m[:3, 3]) @ m[:3, :3]
            # Anchor ends of each garment so cuffs and seams stay attached.
            w = np.sin(np.pi * flex) ** 2
            strain = (
                (
                    0.10 * impact * self.plan.art.impact
                    + 0.025 * min(1, abs(self.pose.spring[0]) / 8)
                )
                * power
                * w
                * compliance
            )
            sy = 1 - strain
            sx = 1 / np.sqrt(sy)
            factors = np.stack((sx, sy, sx), axis=1)
            verts[idx] = (local * factors) @ m[:3, :3].T + m[:3, 3]
            normals[idx] = ((normals[idx] @ m[:3, :3]) / factors) @ m[:3, :3].T

    def shade(
        self,
        rgba,
        pixel,
        face,
        z,
        n,
        shade,
        edge,
        world,
        cam,
        depth,
        normals,
        key_light,
    ):
        self.depth = depth
        a = self.plan.art
        r = self.renderer
        levels = r.ramps.shape[1]
        mat = r.mats[face]
        start = perf_counter()
        if a.stabilize:
            # A triangle's central normal follows the geometry even when its visible pixel count changes.
            center = normals[r.faces].mean(axis=1) @ cam.T
            center /= np.maximum(1e-8, np.linalg.norm(center, axis=1, keepdims=True))
            center = np.where(center[:, 2:3] < 0, -center, center)
            anchor = np.clip(
                np.floor((0.16 + 0.74 * np.maximum(0, center @ key_light)) * levels),
                0,
                levels - 1,
            )[face]
            mask = (abs(anchor - shade) <= 1) & ~edge
            shade = np.where(
                mask, np.rint(shade + a.stabilize * (anchor - shade)), shade
            ).astype(int)
        if a.palette_steps or a.stabilize:
            steps = min(levels, a.palette_steps or self.factors[-1])
            shade = np.rint(
                np.rint(shade * (steps - 1) / (levels - 1)) * (levels - 1) / (steps - 1)
            ).astype(int)
        shade = np.maximum(
            0,
            shade - np.rint(a.outline * 2 * edge * np.maximum(0, n[:, 0])).astype(int),
        )
        rim = (
            a.rim * self.factors[4] * np.maximum(0, -n[:, 0]) * (1 - abs(n[:, 2])) ** 2
        )
        shade = np.minimum(levels - 1, shade + np.rint(rim * 2).astype(int))
        shade = contour_shade(depth, pixel, mat, shade, n, a.outline)
        base = r.ramps[mat, shade]
        rgba[pixel, :3] = base
        if a.retouches:
            from ..render import project, BASE

            winners = np.full(depth.shape, -1, int)
            winners.flat[pixel] = np.arange(len(pixel))
            for mark in a.retouches:
                if (
                    mark.size != min(self.size)
                    or not mark.time <= self.phase <= mark.time + mark.span
                ):
                    continue
                pt = project(
                    self.stage.anchor(mark, self.phase)[None], self.size, self.yaw
                )[0][0]
                x, y = np.floor(pt[:2]).astype(int)
                if not (0 <= x < self.size[0] and 0 <= y < self.size[1]):
                    continue
                hit = winners[y, x]
                if (
                    hit < 0
                    or abs(z[hit] - pt[2]) > 5
                    or r.layer_names[r.layers[face[hit]]] != mark.layer
                ):
                    continue
                base[hit] = r.ramps[
                    list(BASE).index(mark.material), round(mark.level * (levels - 1))
                ]
                rgba[pixel[hit], :3] = base[hit]
        self.timings["refine_ms"] = (perf_counter() - start) * 1000
        start = perf_counter()
        values = base.astype(int)
        for source, color, power in self.stage.lights():
            delta = (source - world) @ cam.T
            dist = np.linalg.norm(delta, axis=1)
            facing = np.maximum(0, (n * delta).sum(axis=1) / np.maximum(0.1, dist))
            energy = (
                a.lighting
                * self.factors[4]
                * power
                * np.maximum(0, 1 - dist / 65) ** 2
                * (0.4 + 0.6 * facing)
            )
            band = np.clip(np.rint(energy * 6), 0, 4).astype(int)
            pigment = np.array(list(bytes.fromhex(color[1:])))
            bright = r.ramps[mat, np.minimum(levels - 1, shade + band)]
            tint = (band * 0.145)[:, None]
            lit = np.rint(bright * (1 - tint) + pigment * tint).astype(int)
            values += lit - base
        values = np.clip(values, 0, 255).astype(np.uint8)
        changed = np.any(values != base, axis=1)
        emission = np.zeros_like(rgba)
        emission[pixel[changed], :3] = values[changed]
        emission[pixel[changed], 3] = 255
        self.emissive = Image.fromarray(emission.reshape(self.size[1], self.size[0], 4))
        self.timings["lighting_ms"] = (perf_counter() - start) * 1000
