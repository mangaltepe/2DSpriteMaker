"""Precomputed secondary influences for existing meshes, with rigid material exceptions."""

import numpy as np


class Bindings:
    def __init__(self):
        self.parts = []
        self.loose = []

    def bind(self, mesh, v, first, rig):
        parent = mesh.joint
        layer = mesh.layer
        rigid = layer in ("armor", "equipment", "ornament")
        child = None
        if parent == "spine":
            child = "chest"
            offset = (0, 24, 0)
            weight = (
                np.full(len(v), float(v[:, 1].mean() > 20))
                if rigid
                else np.clip((v[:, 1] - 7) / 26, 0, 1)
            )
        elif parent == "cloak":
            child = "capeTip"
            offset = (0, -32, -2)
            weight = np.clip((-v[:, 1] - 9) / 55, 0, 1)
        elif not rigid and parent in ("Lhip", "Rhip", "Larm", "Rarm"):
            child = parent[0] + ("knee" if parent.endswith("hip") else "elbow")
            offset = rig[child][1]
            weight = np.clip((offset[1] + 9 - v[:, 1]) / 16, 0, 0.58)
        if child:
            selected = np.flatnonzero(weight > 0.001)
            if len(selected):
                self.parts.append(
                    (
                        first + selected,
                        child,
                        v[selected] - offset,
                        weight[selected, None],
                    )
                )
        if layer == "hair":
            weight = np.clip((18 - v[:, 1]) / 25, 0, 1) ** 2
        elif parent == "root" and layer in ("clothes", "ornament"):
            weight = np.clip((-v[:, 1] - 8) / 45, 0, 1) ** 2
        elif parent.endswith("arm") and layer == "clothes":
            weight = np.clip((-v[:, 1] - 13) / 20, 0, 1) ** 2 * 0.4
        else:
            return
        sel = np.flatnonzero(weight > 0)
        if len(sel):
            self.loose.append((first + sel, parent, weight[sel, None]))

    def deform(self, verts, normals, bind_normals, pose):
        for idx, joint, local, w in self.parts:
            m = pose.world[joint]
            verts[idx] += w * (local @ m[:3, :3].T + m[:3, 3] - verts[idx])
            normals[idx] += w * (bind_normals[idx] @ m[:3, :3].T - normals[idx])
        for idx, joint, w in self.loose:
            if joint == "head":
                delta = np.array(
                    [pose.spring[1] * 0.28, pose.spring[7] * 0.24, pose.spring[4] * 0.7]
                )
            elif joint == "root":
                delta = np.array(
                    [pose.spring[1] * 0.30, pose.spring[2] * 0.14, pose.spring[5] * 0.8]
                )
            else:
                delta = np.array(
                    [pose.spring[1] * 0.24, pose.spring[3] * 0.18, pose.spring[6] * 0.7]
                )
            verts[idx] += w * (pose.world[joint][:3, :3] @ delta)
