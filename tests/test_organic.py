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
from studio.volume.engine import Volumetric
from studio.volume.motion.analysis import analyze, diagnostics
from studio.volume.motion.constraints import solve_chain
from studio.volume.motion.curves import Curve, RotationCurve
from studio.volume.motion.inspection import inspect_clip
from studio.volume.motion.plan import Choreography, Controls, playback_plan
from studio.volume.motion.presets import PRESETS, make_plan
from studio.volume.motion.solver import Performer
from studio.volume.render import PixelBackend
from studio.volume.rig import joints
from studio.volume.spec import Intent, fixture


class ChoreographyTests(unittest.TestCase):
    def test_validation_and_preset_distinction(self):
        dna = fixture(2)
        scores = [make_plan(name, dna) for name in PRESETS]
        self.assertEqual(
            len({p.model_dump_json(exclude={"action", "duration"}) for p in scores}), 16
        )
        for p in scores:
            self.assertEqual(Choreography.model_validate_json(p.model_dump_json()), p)
        data = scores[1].model_dump()
        for changes in [
            {"beats": list(reversed(data["beats"]))},
            {"beats": data["beats"][:-1] + [data["beats"][-1] | {"support": 0.98}]},
            {"limits": {"knee": [125, 1]}},
            {"steps": [dict(side="L", start=0.1, end=0.2)]},
            {"controls": {"weight": float("nan")}},
        ]:
            with (
                self.subTest(changes=list(changes)),
                self.assertRaises(ValidationError),
            ):
                Choreography.model_validate(data | changes)

    def test_velocity_continuity_quaternion_short_arc_and_holds(self):
        times = [0, 0.27, 0.80, 1]
        curve = Curve(times, [[0], [8], [15], [9]], [0, 0, 0, 1])
        quat = RotationCurve(
            times,
            [(0, 145, 0), (0, 173, 0), (0, -164, 0), (0, -146, 0)],
            [0, 0, 0, 1],
            False,
        )
        dt = 1e-5
        for c in (curve, quat):
            left = (c(0.27) - c(0.27 - dt)) / dt
            right = (c(0.27 + dt) - c(0.27)) / dt
            np.testing.assert_allclose(left, right, atol=0.006)
            self.assertGreater(np.linalg.norm(left), 0.05)
        self.assertAlmostEqual(np.linalg.norm(quat(0.55)), 1)
        self.assertGreater(abs(quat(0.5)[2]), 0.98)
        hold = Curve(times, [[0], [7], [7], [12]], [0, 1, 1, 0])
        np.testing.assert_allclose(hold(0.6), [7])

    def test_ik_handles_unreachable_and_collinear_targets(self):
        start = np.zeros(3)
        upper = np.array([0.0, -20, 0])
        lower = np.array([0.0, -15, 0])
        for target in (start, np.array([0.0, -80.0, 0]), np.array([0.0, -15.0, 0])):
            a, b, tip = solve_chain(
                start, np.eye(3), upper, lower, target, upper, 15, 110
            )
            np.testing.assert_allclose(a[:3, :3] @ upper, b[:3, 3], atol=1e-7)
            np.testing.assert_allclose(b[:3, 3] + b[:3, :3] @ lower, tip, atol=1e-7)
            bend = np.degrees(
                np.arccos(np.clip((b[:3, 3] @ (tip - b[:3, 3])) / 300, -1, 1))
            )
            self.assertLessEqual(bend, 110.00001)
            self.assertGreaterEqual(bend, 14.99999)

    def test_continuous_contact_solve_and_foot_lock(self):
        d = fixture(1)
        p = make_plan("Relaxed walk", d)
        solver = Performer(d, joints(d), p, 1)
        # Test separate heel, flat and toe intervals. A different material point supports each roll.
        for a, b in [(0.02, 0.1), (0.16, 0.35), (0.49, 0.61)]:
            samples = []
            for t in np.linspace(a, b, 13):
                pose = solver.sample(t)
                goal, _, planted, pivot = pose.contacts["L"]
                self.assertTrue(planted)
                foot = pose.world["Lfoot"]
                np.testing.assert_allclose(foot[:3, 3], goal, atol=1e-6)
                samples.append((foot @ [*pivot, 1])[:3] + [0, 0, pose.travel])
            np.testing.assert_allclose(np.ptp(samples, axis=0), 0, atol=2e-6)
            self.assertAlmostEqual(samples[0][1], 0)
        for name in PRESETS:
            with self.subTest(action=name):
                rows = analyze(d, make_plan(name, d), np.linspace(0, 1, 21))
                for r in rows:
                    for foot in r["feet"].values():
                        self.assertGreaterEqual(foot["sole"][1], -0.001)
                        if foot["planted"]:
                            self.assertLess(foot["ankle_error_cm"], 0.001)

    def test_contact_diagnostics_and_extreme_valid_inputs(self):
        d = fixture(0)
        for action in ("Walk", "Death"):
            rows = analyze(d, make_plan(action, d), np.linspace(0, 1, 61), 2)
            json.dumps(rows)
            report = diagnostics(rows)
            self.assertLess(report["max_stance_drift_cm"], 0.001)
            self.assertLess(report["max_ground_penetration_cm"], 0.001)
        landing = analyze(d, make_plan("Landing", d), [0, 0.12, 0.20, 0.34])
        heights = [r["feet"]["R"]["sole"][1] for r in landing]
        self.assertGreater(heights[0], heights[1])
        self.assertGreater(heights[1], heights[2])
        self.assertEqual(
            [r["feet"]["R"]["planted"] for r in landing], [False, False, True, True]
        )
        rows[1]["feet"]["L"]["anchor"][0] += 3
        self.assertGreater(diagnostics(rows)["max_stance_drift_cm"], 2.9)

    def test_authored_channel_velocity_and_unreachable_plant(self):
        d = fixture(2)
        data = make_plan("Dodge", d).model_dump()
        data["beats"][1]["tangents"] = {"right": [17, 33, -21]}
        plan = Choreography.model_validate(data)
        solver = Performer(d, joints(d), plan, 1)
        np.testing.assert_array_equal(solver.curve.dv[1, 10:13], [17, 33, -21])
        data["beats"][1]["root"] = [150, 0, 150]
        with self.assertRaisesRegex(ValueError, "leg reach"):
            Performer(d, joints(d), Choreography.model_validate(data), 1)

    def test_loop_resampling_and_inertial_response(self):
        d = fixture(0)
        p = make_plan("Walk", d)
        s = Performer(d, joints(d), p, 1)
        a = s.sample(3 / 12)
        for t in (1.0, 0.63, 0, 0.57):
            s.sample(t)
        b = s.sample(16 / 64)
        for j in a.world:
            np.testing.assert_array_equal(a.world[j], b.world[j])
        np.testing.assert_array_equal(a.spring, b.spring)
        self.assertGreater(np.ptp(s.springs[:, 0]), 0.2)
        np.testing.assert_allclose(
            s.sample(0).spring, s.sample(1 - 1e-6).spring, atol=0.01
        )
        np.testing.assert_allclose(
            s.sample(0).world["chest"], s.sample(1 - 1e-6).world["chest"], atol=0.001
        )
        ref = Performer(
            d, joints(d), p.model_copy(update={"controls": Controls(secondary=0)}), 1
        )
        np.testing.assert_array_equal(ref.sample(0.43).spring, np.zeros(8))
        for act in ("Death", "Heavy sword attack"):
            p = make_plan(act, d)
            loop = playback_plan(p, True)
            self.assertFalse(p.periodic)
            self.assertTrue(loop.periodic)
            solver = Performer(d, joints(d), loop, 1)
            np.testing.assert_allclose(
                solver.sample(0).world["head"],
                solver.sample(1 - 1e-6).world["head"],
                atol=0.001,
            )

    def test_skinning_and_rigid_attachment(self):
        d = fixture(0)
        snapshot = d.model_dump_json()
        renderer = PixelBackend(d)
        p = make_plan("Heavy sword attack", d)
        image = renderer.frame(p, 0.57, (96, 96), 38)
        self.assertEqual(
            image.tobytes(), PixelBackend(d).frame(p, 0.57, (96, 96), 38).tobytes()
        )
        self.assertEqual(d.model_dump_json(), snapshot)
        pose = renderer.performer.sample(0.57)
        transforms = np.stack([pose.world[n] for n in renderer.model.rig])[renderer.ids]
        rigid = (
            np.einsum("nij,nj->ni", transforms[:, :3, :3], renderer.verts)
            + transforms[:, :3, 3]
        )
        vertices = rigid.copy()
        normals = np.einsum("nij,nj->ni", transforms[:, :3, :3], renderer.normals)
        renderer.bindings.deform(vertices, normals, renderer.normals, pose)
        self.assertGreater(np.max(abs(vertices - rigid)), 1)
        hand = renderer.ids == list(renderer.model.rig).index("Rhand")
        self.assertGreater(hand.sum(), 20)
        np.testing.assert_array_equal(vertices[hand], rigid[hand])
        upper = pose.world["Rarm"]
        elbow = pose.world["Relbow"]
        np.testing.assert_allclose(
            (upper @ [*renderer.model.rig["Relbow"][1], 1])[:3], elbow[:3, 3], atol=1e-7
        )
        np.testing.assert_allclose(
            (elbow @ [*renderer.model.rig["Rhand"][1], 1])[:3],
            pose.world["Rhand"][:3, 3],
            atol=1e-7,
        )


class MotionWorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_director_critic_edit_round_trip_and_exports(self):
        d = fixture(2)
        master = {
            "dna": d.model_dump(mode="json"),
            "views": [uri(Image.new("RGBA", (48, 48)))],
            "source": None,
        }
        p = make_plan("Dodge", d, Controls(personality="Agile", weight=0.8))
        score = p.model_dump(mode="json") | {"action": "Duck under the arch"}
        settings = dict(
            direction="Side",
            size=(64, 64),
            intensity=1,
            count=8,
            loop=False,
            preset="Custom",
            iterations=1,
        )
        provider = AsyncMock()
        provider.structured.side_effect = [
            {"action": score["action"], "score": score},
            {
                "observation": "Let the hand settle later",
                "beat_index": 2,
                "replacement": score["beats"][2] | {"t": 0.50},
                "controls": {"follow_through": 1.3},
            },
        ]
        engine = Volumetric()
        frames, m, notes = await engine.animate(provider, master, "Duck", settings)
        self.assertEqual(len(notes), 1)
        self.assertEqual(len(frames), 8)
        self.assertEqual(provider.structured.await_count, 2)
        prompt, images = provider.structured.await_args.args
        self.assertIn("ankle_error_cm", prompt)
        self.assertEqual(images[0], master["views"][0])
        self.assertEqual(len(images), 2)
        self.assertEqual(m["controls"]["weight"], 0.8)
        self.assertEqual(m["beats"][2]["t"], 0.5)
        clip = dict(
            name="Duck",
            master=master,
            motion=m,
            frames=list(map(uri, frames)),
            timeline=list(range(8)),
            fps=12,
            **settings,
        )
        edited, source, _ = await engine.resample(
            clip, settings | {"count": 15, "motion_controls": {"secondary": 0}}
        )
        self.assertEqual(source["controls"]["personality"], "Agile")
        self.assertEqual(m["controls"]["secondary"], 1)
        self.assertEqual(len(edited), 15)
        same, _, _ = await engine.resample(clip, settings | {"count": 15})
        self.assertEqual(same[4].tobytes(), frames[2].tobytes())
        debug = inspect_clip(clip | {"timeline": [1, 4], "replacements": [4]})
        self.assertEqual(len(debug["frames"]), 2)
        self.assertTrue(debug["frames"][1]["edited"])
        self.assertIsNone(debug["frames"][0]["legacy"])
        for target in ("Unity", "Godot"):
            with zipfile.ZipFile(io.BytesIO(bundle(clip, master, target=target))) as z:
                meta = json.loads(z.read("animation.json"))
                self.assertEqual(json.loads(z.read("source/motion.json")), m)
                self.assertEqual(meta["frames"][2]["pivot"], [0.5, 0])
                self.assertEqual(meta["fps"], 12)
                self.assertEqual(
                    Image.open(io.BytesIO(z.read("preview.gif"))).n_frames, 8
                )
                for i, frame in enumerate(frames):
                    individual = Image.open(
                        io.BytesIO(z.read(f"frames/Duck_{i:03}.png"))
                    )
                    self.assertEqual(individual.tobytes(), frame.tobytes())
                    x, y = [meta["frames"][i][k] for k in ("x", "y")]
                    sheet = Image.open(io.BytesIO(z.read("sheet.png")))
                    self.assertEqual(
                        sheet.crop((x, y, x + 64, y + 64)).tobytes(), frame.tobytes()
                    )
                self.assertIn(
                    "Editor/SpriteMakerImport.cs"
                    if target == "Unity"
                    else "animation.tres",
                    z.namelist(),
                )
        self.assertEqual(master["dna"], d.model_dump(mode="json"))

    async def test_legacy_resample_dispatch_and_invalid_director(self):
        d = fixture(2)
        intent = Intent(action="Walk", cycles=2)
        clip = {
            "master": {"dna": d.model_dump(mode="json")},
            "motion": intent.model_dump(),
        }
        cfg = dict(
            size=(48, 48),
            direction="Front",
            intensity=1,
            count=8,
            loop=True,
            iterations=0,
            preset="Walk",
        )
        frames, m, _ = await Volumetric().resample(clip, cfg)
        renderer = PixelBackend(d)
        self.assertEqual(m, intent.model_dump())
        self.assertTrue(
            all(
                f.tobytes() == renderer.frame(intent, i / 8, (48, 48), 0).tobytes()
                for i, f in enumerate(frames)
            )
        )
        provider = AsyncMock()
        provider.structured.return_value = {"action": "bad", "score": {"code": "bad"}}
        with self.assertRaises(ValidationError):
            await Volumetric().animate(provider, clip["master"], "Walk", cfg)
