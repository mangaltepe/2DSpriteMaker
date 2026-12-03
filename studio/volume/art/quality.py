"""Image-space measurements for the art critic, excluding VFX when available."""

import numpy as np


def silhouette_report(images):
    """Report clipping risk, area variation, centroid movement and repeated masks.

    Contact with the image border is a warning, not proof of clipping. Repeated
    masks and area changes can be intentional (holds, perspective, attacks).
    """
    masks = [np.asarray(im.getchannel("A")) > 0 for im in images]
    if not masks:
        return {"samples": 0}
    areas = [int(m.sum()) for m in masks]
    centroids = []
    borders = []
    for i, m in enumerate(masks):
        if np.any(m[0]) or np.any(m[-1]) or np.any(m[:, 0]) or np.any(m[:, -1]):
            borders.append(i)
        y, x = np.nonzero(m)
        centroids.append(np.array([x.mean(), y.mean()]) if len(x) else None)
    movement = []
    overlaps = []
    repeated = []
    for i, (a, b) in enumerate(zip(masks, masks[1:])):
        union = np.count_nonzero(a | b)
        if union:
            overlaps.append(np.count_nonzero(a & b) / union)
            if np.array_equal(a, b):
                repeated.append(i + 1)
        p, q = centroids[i : i + 2]
        if p is not None and q is not None:
            movement.append(float(np.linalg.norm(q - p)))
    return dict(
        samples=len(masks),
        empty_frames=[i for i, area in enumerate(areas) if not area],
        border_contact_frames=borders,
        area_pixels_min=min(areas),
        area_pixels_max=max(areas),
        max_centroid_step_pixels=round(max(movement, default=0), 3),
        min_adjacent_mask_iou=round(min(overlaps), 3) if overlaps else None,
        repeated_mask_frames=repeated,
    )
