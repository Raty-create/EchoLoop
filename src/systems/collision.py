"""World-space axis-aligned collision bounds."""

AABB = tuple[float, float, float, float]


def centered_bounds(x: float, y: float, half_width: float, half_height: float) -> AABB:
    """Return left, right, bottom, and top edges around a center."""
    return x - half_width, x + half_width, y - half_height, y + half_height
