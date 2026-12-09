import unittest
import numpy as np

from studio.volume.motion.mechanics import clear_cross_body, sagittal_shift
from studio.volume.art.refinement import choose_gesture, contour_shade


class RefinementTests(unittest.TestCase):
    def test_anatomical_clearance_transition(self):
        rng = np.random.default_rng(5)
        for _ in range(500):
            breadth = rng.uniform(.5, 2)
            sign = rng.choice([-1, 1])
            x = -sign * 20 * breadth + rng.uniform(-15, 15) * breadth
            z = rng.uniform(-20, 20)
            for y in (-39, -31, 2, 10):
                a = clear_cross_body([x, y-1e-6, z], sign, breadth)
                b = clear_cross_body([x, y+1e-6, z], sign, breadth)
                self.assertLess(np.linalg.norm(a-b), 1e-4)

    def test_balance_respects_grounding_and_reach(self):
        rng = np.random.default_rng(5)
        pos = np.array([0., 70., 0.])
        rig = {s+"hip": (None, np.zeros(3)) for s in "LR"}
        for _ in range(500):
            ground = {s: (np.array([0., 0., rng.uniform(-30, 30)]),
                          np.eye(3), True, np.zeros(3)) for s in "LR"}
            loads = rng.uniform(0, 1, 2)
            estimate = rng.uniform(-50, 50)
            def shift(loads, grounding):
                return sagittal_shift(pos, np.eye(3), rig, ground, loads,
                                      85, estimate, grounding)
            self.assertLessEqual(abs(shift(loads, 1)), 2.5)
            self.assertEqual(shift(loads, 0), 0)
            self.assertEqual(shift([0, 0], 1), 0)
        ground["R"] = (np.array([0., 0., 84.]), np.eye(3), True, np.zeros(3))
        self.assertEqual(shift([1, 1], 1), 0)

    def test_gesture_is_bounded_and_optional(self):
        target = np.array([0., 10., 0.])
        chest = np.eye(4)
        solve = lambda a: (a/2, a)
        screen = np.array([1., 0., 0.])
        a = choose_gesture(target, chest, screen, target, np.array([0.,20.,0.]),
                           solve, 1, .5)
        self.assertLessEqual(np.linalg.norm(a-target), np.sqrt(2)*6 + 1e-8)
        np.testing.assert_array_equal(
            choose_gesture(target, chest, screen, target, target, solve, 0, .5),
            target,
        )

    def test_contour_preserves_palette_range_and_near_surface(self):
        depth = np.array([[-999.,-999.,-999.],[-999.,0.,5.],[-999.,-999.,-999.]])
        pixel, material, shade = np.array([4,5]), np.array([0,1]), np.array([3,3])
        normal = np.array([[1,0,0],[1,0,0]])
        np.testing.assert_array_equal(
            contour_shade(depth, pixel, material, shade, normal, 0), shade)
        np.testing.assert_array_equal(
            contour_shade(depth, pixel, material, shade, normal, 1), [0,2])
