import unittest
from types import SimpleNamespace
import numpy as np
from PIL import Image, ImageDraw

from studio.volume.motion.dynamics import gait_pitch, bake_springs, sample_springs
from studio.volume.motion.constraints import feet
from studio.volume.art.quality import silhouette_report


class ContinuousDynamicsTests(unittest.TestCase):
    def test_foot_roll_and_ankle_velocity_at_transitions(self):
        eps = 1e-8
        for duty in (0.32, 0.55, 0.72):
            plan = SimpleNamespace(gait=SimpleNamespace(
                stance=duty, distance=57, lift=13
            ))
            for t in (0, 0.2*duty, 0.72*duty, duty, (1+duty)/2):
                left, right = gait_pitch((t-eps)%1, duty), gait_pitch((t+eps)%1, duty)
                center = gait_pitch(t, duty)
                self.assertAlmostEqual(left, right, places=8)
                self.assertAlmostEqual((center-left)/eps, (right-center)/eps, delta=0.005)
                def ankle(time):
                    return feet(plan, time % 1, 1, 1, 1)["L"][0]
                np.testing.assert_allclose(
                    (ankle(t)-ankle(t-eps))/eps,
                    (ankle(t+eps)-ankle(t))/eps,
                    atol=0.005,
                )

    def test_periodic_spring_state_and_hermite_seam(self):
        rng = np.random.default_rng(20261203)
        for duration in (0.25, 0.65, 1.14, 6):
            n = max(48, round(duration*96))
            dt = duration / n
            omega = np.array([10, 8, 14, 17, 16, 9, 12, 19])
            force = rng.uniform(-1400, 1400, (n, 8))
            values, rates = bake_springs(force, omega, dt, True)
            np.testing.assert_allclose(values[0], values[-1], atol=1e-10)
            np.testing.assert_allclose(rates[0], rates[-1], atol=1e-10)
            np.testing.assert_allclose(
                rates[1:], rates[:-1]+dt*(-0.44*force-omega**2*values[:-1]-1.55*omega*rates[:-1]),
                atol=1e-10,
            )
            eps = 1e-8
            left = (values[-1]-sample_springs(values, rates, 1-eps, duration))/eps
            right = (sample_springs(values, rates, eps, duration)-values[0])/eps
            np.testing.assert_allclose(left, right, atol=0.02)
            for i in (0, n//2, n):
                np.testing.assert_allclose(sample_springs(values, rates, i/n, duration), values[i])
        values, rates = bake_springs(np.zeros((48,8)), np.ones(8)*12, 0.01, False)
        self.assertFalse(np.any(values))
        self.assertFalse(np.any(rates))

    def test_silhouette_quality_flags_are_measurable(self):
        frames = []
        for rect in ((2,2,4,4), (2,2,4,4), (3,2,5,4), (0,0,2,2), None):
            im = Image.new("RGBA", (8,8))
            if rect:
                ImageDraw.Draw(im).rectangle(rect, fill="white")
            frames.append(im)
        report = silhouette_report(frames)
        self.assertEqual(report["empty_frames"], [4])
        self.assertEqual(report["border_contact_frames"], [3])
        self.assertEqual(report["repeated_mask_frames"], [1])
        self.assertEqual(report["area_pixels_max"], 9)
        self.assertEqual(report["area_pixels_min"], 0)
        self.assertEqual(report["min_adjacent_mask_iou"], 0.0)
        self.assertEqual(silhouette_report([]), {"samples": 0})
