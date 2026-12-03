import io
import json
import unittest
import zipfile
from unittest.mock import AsyncMock

import numpy as np
from PIL import Image
from pydantic import ValidationError
from studio.exporting import bundle
from studio.pixels import uri
from studio.volume.art.effects import Stage
from studio.volume.art.plan import (
    Art,
    ArtReview,
    Cue,
    Performance,
    Retouch,
    direct,
    playback,
)
from studio.volume.art.pose import Clock, actor_time
from studio.volume.art.render import composite, ORDER
from studio.volume.engine import Volumetric
from studio.volume.motion.plan import Controls
from studio.volume.motion.presets import make_plan
from studio.volume.render import PixelBackend, project
from studio.volume.spec import fixture


def blank_look(**changes):
    return Art(
        **(
            dict(
                pose=0,
                timing=0,
                deform=0,
                smear=0,
                particles=0,
                lighting=0,
                rim=0,
                outline=0,
                stabilize=0,
                shadow=0,
                events=[],
            )
            | changes
        )
    )


class ArtTests(unittest.TestCase):
    def setUp(self):
        self.d = fixture(0)
        self.base = make_plan("Heavy sword attack", self.d)
        self.r = PixelBackend(self.d)

    def test_validated_score_round_trip_and_limits(self):
        plan = direct(self.base, Art())
        self.assertEqual(Performance.model_validate_json(plan.model_dump_json()), plan)
        cue = plan.art.events[0].model_dump()
        for edit in (
            {"depth": "shell"},
            {"time": -0.1},
            {"span": 0},
            {"seed": -1},
            {"opacity_curve": [1, 4]},
            {"color": "gold"},
            {"code": "x"},
        ):
            with self.assertRaises(ValidationError):
                Cue.model_validate(cue | edit)
        with self.assertRaises(ValidationError):
            Art(events=[cue] * 17)
        with self.assertRaises(ValidationError):
            ArtReview(observation="change a cue", event_index=0)

    def test_disabled_matches_organic_exactly_and_keeps_dna(self):
        original = (self.base.model_dump_json(), self.d.model_dump_json())
        plan = direct(self.base, blank_look())
        for t in (0.58, 0, 1, 0.25):
            for yaw in (0, 110):
                ref = self.r.frame(self.base, t, (64, 64), yaw)
                self.assertEqual(
                    self.r.frame(plan, t, (64, 64), yaw).tobytes(), ref.tobytes()
                )
        self.assertEqual(
            original, (plan.base.model_dump_json(), self.d.model_dump_json())
        )

    def test_time_holds_anticipation_contacts_and_loop(self):
        base = make_plan("Heavy sword attack", self.d, Controls(anticipation=1.48))
        p = direct(base, Art(profile="Stylized Action", exposure="twos"))
        clock = Clock(base, p.art)
        phases = [clock(t) for t in np.linspace(0, 1, 301)]
        self.assertTrue(np.all(np.diff(phases) >= 0))
        self.assertLess(len(set(phases)), 32)
        beat = next(b for b in base.beats if b.impact)
        sample = actor_time(beat.t, base)
        self.assertIn(sample, clock.y)
        self.r.frame(p, 0.5, (64, 64), 38)
        scene = self.r.scene
        self.assertAlmostEqual(scene.actor.score_time(sample), beat.t, places=7)
        impact = next(c for c in scene.cues if c.event == "impact")
        self.assertAlmostEqual(impact.time, sample)
        closed = playback(p, True)
        self.assertTrue(closed.base.periodic)
        for t in (0, 1):
            im = self.r.frame(closed, t, (64, 64), 38)
            if t == 0:
                first = im
            else:
                self.assertEqual(first.tobytes(), im.tobytes())
        walk = direct(make_plan("Walk", self.d), Art())
        self.r.frame(walk, 0.3, (64, 64), 38)
        scene = self.r.scene
        for phase in (0.07, 0.20, 0.30):
            pose = scene.sample(scene.clock(phase))
            goal, _, planted, pivot = pose.contacts["L"]
            self.assertTrue(planted)
            np.testing.assert_allclose(pose.world["Lfoot"][:3, 3], goal, atol=1e-5)
            self.assertAlmostEqual((pose.world["Lfoot"] @ [*pivot, 1])[1], 0, places=5)

    def test_continuous_clock_preserves_key_poses_holds_and_velocity(self):
        self.assertEqual(Art().exposure, "ones")
        for score in (self.base, make_plan("Relaxed walk", self.d)):
            clock = Clock(score, Art(profile="Stylized Action"))
            # At a periodic endpoint, phase 1 is intentionally wrapped to 0.
            end = -1 if score.periodic else len(clock.x)
            for x, y in zip(clock.x[:end], clock.y[:end]):
                self.assertAlmostEqual(clock(x), y, places=9)
            samples = np.array([clock(t) for t in np.linspace(0, 1, 2001, endpoint=False)])
            self.assertTrue(np.all(np.diff(samples) >= -1e-10))
            for i in range(1, len(clock.x) - 1):
                x = clock.x[i]
                eps = min(clock.x[i] - clock.x[i - 1], clock.x[i + 1] - x) * 1e-5
                left = (clock(x) - clock(x - eps)) / eps
                right = (clock(x + eps) - clock(x)) / eps
                self.assertAlmostEqual(left, right, delta=0.003)
            for i, (a, b) in enumerate(zip(clock.y, clock.y[1:])):
                if a == b:
                    self.assertEqual(clock((clock.x[i] + clock.x[i + 1]) / 2), a)
            if score.periodic:
                eps = 1e-6
                self.assertAlmostEqual(
                    (1 - clock(1 - eps)) / eps, clock(eps) / eps, delta=0.003
                )
            identity = Clock(score, Art(timing=0))
            for t in (0.1, 0.37, 0.83):
                self.assertAlmostEqual(identity(t), t, places=9)

    def test_camera_staging_and_rigid_equipment(self):
        plan = direct(self.base, Art(expression="Powerful", timing=0))
        impact = next(b.t for b in self.base.beats if b.impact)
        self.r.frame(plan, impact, (96, 96), 38)
        scene = self.r.scene
        m = np.stack([scene.pose.world[name] for name in self.r.model.rig])[self.r.ids]
        vertices = np.einsum("nij,nj->ni", m[:, :3, :3], self.r.verts) + m[:, :3, 3]
        old = vertices.copy()
        scene.deform(vertices, self.r.normals.copy())
        gear = np.unique(
            self.r.faces[
                np.isin(
                    self.r.layers,
                    [self.r.layer_names.index(k) for k in ("equipment", "armor")],
                )
            ]
        )
        self.assertGreater(len(gear), 50)
        np.testing.assert_array_equal(old[gear], vertices[gear])
        self.assertGreater(abs(old - vertices).max(), 0.1)
        self.r.frame(plan, impact, (96, 96), 110)
        self.assertNotEqual(scene.score.beats, self.r.scene.score.beats)
        self.assertEqual(plan.base, self.base)

    def test_local_lighting_semantic_layers_and_fixed_palette(self):
        dna = fixture(1)
        r = PixelBackend(dna)
        base = make_plan("Spell casting", dna)
        c = Cue(
            event="spell_charge",
            time=0,
            span=1,
            kind="charge",
            light=1,
            attachment="left_hand",
            color="#ff6611",
        )
        art = blank_look(lighting=1, events=[c], stabilize=1, palette_steps=3)
        plan = direct(base, art)
        parts = {}
        im = r.frame(plan, 0.52, (96, 96), 38, layer_maps=parts)
        self.assertEqual(im.tobytes(), composite(parts).tobytes())
        semantics = [key for key in parts if key.startswith("body-")]
        self.assertEqual(
            parts["character"].tobytes(), composite(parts, semantics).tobytes()
        )
        body = np.array(parts["character"])
        emission = np.array(parts["emissive"])
        touched = emission[:, :, 3] != 0
        self.assertGreater(touched.sum(), 0)
        self.assertTrue(np.all(body[touched, 3] == 255))
        self.assertLess(touched.sum(), (body[:, :, 3] != 0).sum() // 2)
        colors = set(map(tuple, body[body[:, :, 3] != 0, :3]))
        self.assertLessEqual(colors, set(map(tuple, r.ramps.reshape(-1, 3))))
        far = direct(
            base,
            art.model_copy(
                update={"events": [c.model_copy(update={"offset": (130, 130, 130)})]}
            ),
        )
        distant = {}
        r.frame(far, 0.52, (96, 96), 38, layer_maps=distant)
        self.assertIsNone(distant["emissive"].getbbox())
        self.assertEqual(distant["character"].tobytes(), parts["character"].tobytes())

    def test_visible_socket_retouch_respects_layer_resolution_and_depth(self):
        p = direct(self.base, blank_look())
        size, yaw, t = (96, 96), 38, 0.42
        parts = {}
        original = self.r.frame(p, t, size, yaw, layer_maps=parts)
        scene = self.r.scene
        hand = scene.pose.world["Rhand"]
        visible = np.asarray(parts["body-equipment"])[:, :, 3] > 0
        y, x = np.column_stack(np.nonzero(visible))[visible.sum() // 2]
        _, camera = project(np.zeros((1, 3)), size, yaw)
        point = (
            np.array(
                [
                    (x + 0.5 - 48) * 216 / 96,
                    (96 * 0.95 - y - 0.5) * 216 / 96,
                    scene.depth[y, x],
                ]
            )
            @ camera
        )
        point[1] /= self.d.height
        offset = (point - hand[:3, 3]) @ hand[:3, :3]
        mark = Retouch(
            attachment="right_hand",
            offset=tuple(offset),
            layer="equipment",
            material="crystal",
            size=96,
        )

        def render(mark, size):
            look = blank_look(retouches=[mark])
            return self.r.frame(direct(self.base, look), t, size, yaw)

        changed = np.asarray(render(mark, size))
        changed_pixels = np.any(changed != np.asarray(original), axis=2)
        self.assertEqual(changed_pixels.sum(), 1)
        self.assertTrue(changed_pixels[y, x])
        self.assertEqual(
            render(mark.model_copy(update={"layer": "hair"}), size).tobytes(),
            original.tobytes(),
        )
        self.assertEqual(
            render(mark.model_copy(update={"size": 128}), size).tobytes(),
            original.tobytes(),
        )
        shifted = point - camera[2] * 15 / self.d.height
        occluded = mark.model_copy(
            update={"offset": tuple((shifted - hand[:3, 3]) @ hand[:3, :3])}
        )
        self.assertEqual(render(occluded, size).tobytes(), original.tobytes())

    def test_profile_personality_and_repeat_exposures(self):
        d = fixture(1)
        r = PixelBackend(d)
        score = make_plan("Spell casting", d)

        def frame(profile, expression):
            plan = direct(score, Art(profile=profile, expression=expression, events=[]))
            return r.frame(plan, 0.38, (64, 64), 38).tobytes()

        self.assertNotEqual(
            frame("Cinematic Pixel Art", "Elegant"),
            frame("Cinematic Pixel Art", "Fatigued"),
        )
        self.assertNotEqual(
            frame("Retro", "Grounded"), frame("High Detail", "Grounded")
        )
        held = direct(score, Art(exposure="twos"))
        first = r.frame(held, 0.22, (64, 64), 38)
        self.assertEqual(first.tobytes(), r.frame(held, 0.2201, (64, 64), 38).tobytes())

    def test_seeded_effects_follow_socket_and_depth(self):
        cue = Cue(
            kind="sparks",
            event="impact",
            time=0.1,
            span=0.88,
            space="world",
            attachment="left_hand",
            offset=(1, 5, 2),
            velocity=(4, 8, 2),
            gravity=-4,
        )
        art = blank_look(particles=1, events=[cue])
        p = direct(self.base, art)
        im = self.r.frame(p, 3 / 12, (96, 96), 38)
        scene = self.r.scene
        stage = Stage(scene, 0.25)
        _, _, origin = stage.actors[0]
        dt = (0.25 - cue.time) * self.base.duration
        np.testing.assert_allclose(
            origin,
            stage.anchor(cue, cue.time)
            + np.array(cue.velocity) * dt
            + [0, -2 * dt**2, 0],
        )
        hidden = np.full((96, 96), 1e5)
        self.assertIsNone(stage.draw(hidden)["particles"].getbbox())
        clear = np.full((96, 96), -999)
        first = stage.draw(clear)["particles"]
        self.assertIsNotNone(first.getbbox())
        self.r.frame(p, 0.84, (96, 96), 38)
        self.assertEqual(im.tobytes(), self.r.frame(p, 16 / 64, (96, 96), 38).tobytes())
        changed = direct(
            self.base,
            art.model_copy(
                update={
                    "events": [
                        cue.model_copy(update={"seed": 271, "depth": "foreground"})
                    ]
                }
            ),
        )
        self.r.frame(changed, 0.25, (96, 96), 38)
        second = self.r.scene.stage.draw(hidden)["particles"]
        self.assertIsNotNone(second.getbbox())
        self.assertNotEqual(first.tobytes(), second.tobytes())


class ArtisticWorkflow(unittest.IsolatedAsyncioTestCase):
    async def test_director_critic_resample_exports_and_manual_edits(self):
        dna = fixture(1)
        master = dict(
            dna=dna.model_dump(mode="json"),
            views=[uri(Image.new("RGBA", (32, 32)))],
            source=None,
        )
        cfg = dict(
            direction="Front",
            camera_yaw=38,
            intensity=1,
            size=(64, 64),
            count=5,
            fps=12,
            loop=False,
            preset="Spell casting",
            iterations=1,
            artistic={"element": "lightning"},
        )
        cue = direct(make_plan("Spell casting", dna), Art()).art.events[0]
        provider = AsyncMock()
        provider.structured.side_effect = [
            {"action": "Spell casting", "look": {"expression": "Elegant"}},
            {
                "observation": "Keep the light close to the hand",
                "event_index": 0,
                "revised_event": cue.model_dump() | {"color": "#83adff"},
                "adjustments": {"rim": 0.3},
            },
        ]
        eng = Volumetric()
        frames, source, notes = await eng.animate(provider, master, "Wizard", cfg)
        self.assertEqual(provider.structured.await_count, 2)
        self.assertEqual(len(provider.structured.await_args.args[1]), 3)
        self.assertIn("Ground diagnostics", provider.structured.await_args.args[0])
        self.assertEqual(len(notes), 1)
        self.assertEqual(source["art"]["events"][0]["color"], "#83adff")
        self.assertEqual(source["art"]["expression"], "Elegant")
        self.assertEqual(source["art"]["rim"], 0.3)
        clip = cfg | dict(
            name="Cast",
            master=master,
            motion=source,
            timeline=list(range(5)),
            frames=list(map(uri, frames)),
        )
        new, same, _ = await eng.resample(clip, cfg | {"count": 9})
        self.assertEqual(new[4].tobytes(), frames[2].tobytes())
        self.assertEqual(same, source)
        _, legacy, _ = await eng.resample(clip, cfg | {"artistic_enabled": False})
        self.assertEqual(legacy, source["base"])
        replacement = Image.new("RGBA", (64, 64), (44, 120, 39, 255))
        clip.update(
            timeline=[0, 2, 4],
            replacements=[2],
            frames=[uri(frames[0]), uri(replacement), uri(frames[4])],
        )
        for target in ("Godot", "Unity"):
            with zipfile.ZipFile(
                io.BytesIO(bundle(clip, master, target=target, artistic_passes=True))
            ) as z:
                self.assertEqual(json.loads(z.read("animation.json"))["frame_count"], 3)
                self.assertEqual(json.loads(z.read("source/motion.json")), source)
                self.assertEqual(
                    json.loads(z.read("passes/composition.json"))["order"], list(ORDER)
                )
                for i, expected in enumerate((frames[0], replacement, frames[4])):
                    plates = {
                        key: Image.open(io.BytesIO(z.read(f"passes/{key}/{i:03}.png")))
                        for key in ORDER
                    }
                    self.assertEqual(composite(plates).tobytes(), expected.tobytes())
                self.assertIn("sheet.png", z.namelist())
                self.assertIn("preview.gif", z.namelist())
