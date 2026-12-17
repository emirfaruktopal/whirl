"""Wheel geometry. No Qt. Angles are clockwise degrees from 12 o'clock, y grows down."""

from __future__ import annotations

import math

HUB = -1


def span(n: int) -> float:
    return 360.0 / n


def center_angle(i: int, n: int) -> float:
    return i * span(n)


def slice_at(dx: float, dy: float, n: int, inner: float, outer: float) -> int | None:
    """Slice under offset (dx, dy) from the centre; HUB inside the inner radius;
    None outside the outer radius or when there are no slices."""
    r = math.hypot(dx, dy)
    if r < inner:
        return HUB
    if r > outer or n <= 0:
        return None
    angle = math.degrees(math.atan2(dx, -dy)) % 360.0
    return int(((angle + span(n) / 2) % 360.0) // span(n)) % n


def point_at(angle: float, radius: float) -> tuple[float, float]:
    rad = math.radians(angle)
    return radius * math.sin(rad), -radius * math.cos(rad)


def clamp(x: float, y: float, w: float, h: float, radius: float) -> tuple[float, float]:
    """Keep the whole wheel on screen when the cursor is near an edge."""
    return min(max(x, radius), max(radius, w - radius)), min(max(y, radius), max(radius, h - radius))
