import unittest
import numpy as np
from studio.volume.design.geometry import Deform, Compose, FitBounds, fit_vertices, deform_vertices, tessellate


class CreativeModifiersTests(unittest.TestCase):
    def setUp(self):
        self.vertices = np.array([[x,y,z] for y in (0.,10.) for x in (-1.,1.) for z in (-1.,1.)])

    def test_identity(self):
        for kind in ("twist", "taper", "bend"):
            np.testing.assert_allclose(deform_vertices(self.vertices, Deform(kind=kind, amount=0)), self.vertices)

    def test_taper(self):
        v = deform_vertices(self.vertices, Deform(kind="taper", amount=-0.5))
        np.testing.assert_allclose(v[:4], self.vertices[:4])
        np.testing.assert_allclose(v[4:,0], self.vertices[4:,0]*0.5)
        np.testing.assert_allclose(v[4:,2], self.vertices[4:,2]*0.5)

    def test_twist_preserves_radial_distance(self):
        v = deform_vertices(self.vertices, Deform(kind="twist", amount=90))
        np.testing.assert_allclose(np.linalg.norm(v[:,[0,2]], axis=1), np.linalg.norm(self.vertices[:,[0,2]], axis=1))
        np.testing.assert_allclose(v[:,1], self.vertices[:,1])

    def test_bend_moves_top(self):
        v = deform_vertices(self.vertices, Deform(kind="bend", amount=45))
        np.testing.assert_allclose(v[:4], self.vertices[:4])
        self.assertFalse(np.allclose(v[4:], self.vertices[4:]))

    def test_fit_aspect(self):
        v = fit_vertices(self.vertices, FitBounds(size=(4, 10, None)))
        np.testing.assert_allclose(np.ptp(v, axis=0), [2, 10, 2])
        np.testing.assert_allclose((v.min(axis=0)+v.max(axis=0))/2, 0)

    def test_fit_independent(self):
        v = fit_vertices(self.vertices, FitBounds(size=(4, 5, None), preserve_aspect=False))
        np.testing.assert_allclose(np.ptp(v, axis=0), [4, 5, 2])

    def test_fit_invalid(self):
        with self.assertRaises(ValueError):
            fit_vertices(self.vertices, FitBounds(size=(None, None, None)))

    def test_invalid_taper(self):
        with self.assertRaises(ValueError):
            deform_vertices(self.vertices, Deform(kind="taper", amount=-1))

    def test_composed_geometry(self):
        shape = {"op":"loft","rings":[[0,2,2,0,0,0],[5,2,2,0,0,0],[10,2,2,0,0,0]]}
        base = Compose(op="compose", pieces=[{"shape":shape}])
        changed = Compose(op="compose", pieces=[{"shape":shape,"modifiers":[{"kind":"taper","amount":-0.4},{"kind":"twist","amount":30}]}])
        a, fa = tessellate(base)
        b, fb = tessellate(changed)
        np.testing.assert_array_equal(fa,fb)
        self.assertFalse(np.allclose(a,b))
        self.assertTrue(np.isfinite(b).all())


if __name__ == "__main__":
    unittest.main()
