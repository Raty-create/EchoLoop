"""Find wall-safe routes for an actor's foot-aligned AABB."""

from collections.abc import Callable
from heapq import heappop, heappush
from math import ceil, hypot, inf

from systems.collision import AABB, centered_bounds

Point = tuple[float, float]
Cell = tuple[int, int]


class ChaseNavigation:
    def __init__(self, width: int, height: int, cell_size: float, footprint: Point,
                 intersects_solid: Callable[[AABB], bool], hazards: tuple[AABB, ...]) -> None:
        self.width, self.height = width, height
        self.cell_size = cell_size
        self.half_width, self.half_height = footprint[0] / 2, footprint[1] / 2
        self.intersects_solid = intersects_solid
        self.hazards = hazards

    def cell(self, point: Point) -> Cell:
        return round(point[0] / self.cell_size), round(point[1] / self.cell_size)

    def _point(self, cell: Cell) -> Point:
        return cell[0] * self.cell_size, cell[1] * self.cell_size

    def _blocked_sweep(self, start: Point, end: Point, hazards: tuple[AABB, ...]) -> bool:
        x, y = start
        nx, ny = end
        left = min(x, nx) - self.half_width
        right = max(x, nx) + self.half_width
        bottom = min(y, ny) - self.half_height
        top = max(y, ny) + self.half_height
        if left < 0 or right > self.width or bottom < 0 or top > self.height:
            return True
        return self.intersects_solid((left, right, bottom, top)) or any(
            left <= r and right >= l and bottom <= t and top >= b for l, r, b, t in hazards
        )

    def segment_clear(self, start: Point, end: Point, *, avoid_hazards: bool = False) -> bool:
        hazards = self.hazards if avoid_hazards else ()
        x, y = start
        dx, dy = end[0] - x, end[1] - y
        if dx == 0 or dy == 0:
            return not self._blocked_sweep(start, end, hazards)
        # Small swept boxes follow the diagonal without treating its entire
        # bounding rectangle as an obstacle.
        samples = max(1, ceil(max(abs(dx), abs(dy)) / 4))
        previous = start
        for i in range(1, samples + 1):
            point = x + dx * i / samples, y + dy * i / samples
            if self._blocked_sweep(previous, point, hazards):
                return False
            previous = point
        return True

    def _anchors(self, endpoint: Point) -> dict[Cell, float]:
        column, row = self.cell(endpoint)
        links = {}
        for x in range(column - 1, column + 2):
            for y in range(row - 1, row + 2):
                point = self._point((x, y))
                if self.segment_clear(endpoint, point, avoid_hazards=True):
                    links[x, y] = hypot(point[0] - endpoint[0], point[1] - endpoint[1])
        return links

    def route(self, start: Point, goal: Point) -> list[Point]:
        """Search the grid with Euclidean A* and exact endpoint connections."""
        goal_links = self._anchors(goal)
        if not goal_links:
            return []

        def heuristic(cell: Cell) -> float:
            x, y = self._point(cell)
            return hypot(goal[0] - x, goal[1] - y)

        frontier = []
        costs = self._anchors(start)
        previous: dict[Cell, Cell | None] = dict.fromkeys(costs)
        for cell, cost in costs.items():
            estimate = heuristic(cell)
            heappush(frontier, (cost + estimate, estimate, cost, cell))
        best = inf
        destination = None
        while frontier:
            total, _, cost, cell = heappop(frontier)
            if total >= best:
                break
            if cost != costs[cell]:
                continue
            if cell in goal_links and cost + goal_links[cell] < best:
                best = cost + goal_links[cell]
                destination = cell
            x, y = cell
            for neighbor in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                next_cost = cost + self.cell_size
                if next_cost >= costs.get(neighbor, inf):
                    continue
                if self._blocked_sweep(self._point(cell), self._point(neighbor), self.hazards):
                    continue
                costs[neighbor] = next_cost
                previous[neighbor] = cell
                estimate = heuristic(neighbor)
                heappush(frontier, (next_cost + estimate, estimate, next_cost, neighbor))

        if destination is None:
            return []
        route = [goal]
        while destination is not None:
            route.append(self._point(destination))
            destination = previous[destination]
        route.reverse()
        return route
