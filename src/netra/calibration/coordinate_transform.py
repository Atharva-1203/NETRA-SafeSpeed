"""Image-to-world planar coordinate transforms."""

from __future__ import annotations

import math

import numpy as np


def image_point_to_world(
    point_px: tuple[float, float],
    homography_matrix: list[list[float]] | None,
) -> tuple[float, float] | None:
    """Project an image (x, y) pixel point onto the calibrated world (X, Y) plane in metres."""
    if homography_matrix is None:
        return None
    h = np.asarray(homography_matrix, dtype=np.float64)
    if h.shape != (3, 3):
        return None

    vec = np.array([point_px[0], point_px[1], 1.0], dtype=np.float64)
    res = h @ vec
    if abs(res[2]) < 1e-9 or not np.all(np.isfinite(res)):
        return None
    return (float(res[0] / res[2]), float(res[1] / res[2]))


def world_point_to_longitudinal(
    world_xy: tuple[float, float],
    road_axis_world: tuple[float, float] = (0.0, 1.0),
) -> float:
    """Project world (X, Y) onto the unit road axis vector to get longitudinal metres."""
    ax, ay = road_axis_world
    norm = math.hypot(ax, ay)
    if norm < 1e-9:
        return world_xy[1]
    ux, uy = ax / norm, ay / norm
    return world_xy[0] * ux + world_xy[1] * uy
