"""Conservative AABB overlap diagnostics, not exact mesh collision."""
import numpy as np


def overlap_pairs(bounds, tolerance=0.05):
    if not np.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Tolerance must be finite and nonnegative")
    pairs = []
    for i, (name, lo, hi) in enumerate(bounds):
        for other, low, high in bounds[i+1:]:
            overlap = np.minimum(hi, high) - np.maximum(lo, low)
            if np.all(overlap > tolerance):
                pairs.append({"components":[name,other],
                              "overlap_cm":overlap.tolist(),
                              "box_overlap_cm3":float(np.prod(overlap))})
    return pairs


def inspect_collisions(design, tolerance=0.05):
    rig = design.hierarchy()
    offsets = {}
    def resolve(joint):
        if joint not in offsets:
            parent, offset = rig[joint]
            offsets[joint] = np.asarray(offset,float) + (resolve(parent) if parent else 0)
        return offsets[joint]
    for joint in rig:
        resolve(joint)
    bounds = []
    for mesh in design.meshes():
        v = mesh.vertices + offsets[mesh.joint]
        bounds.append((mesh.component, v.min(axis=0), v.max(axis=0)))
    pairs = overlap_pairs(bounds,tolerance)
    return {"method":"rest-offset AABB broad phase", "exact_collision":False,
            "note":"Ignores joint rotations and skin deformation. Intentional layering can overlap; candidates are not confirmed collisions.",
            "candidate_count":len(pairs),"candidates":pairs[:100],"truncated":len(pairs)>100}
