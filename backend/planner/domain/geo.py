"""Route geometry: distances, nearest-point projection and simplification.

Points on the globe are converted to unit vectors so that a KD-tree can answer
"how far is this station from the route, and at which mile?" in microseconds.
"""

import numpy as np
from scipy.spatial import cKDTree

EARTH_RADIUS_MILES = 3958.8


def unit_vectors(lats, lons) -> np.ndarray:
    lat, lon = np.radians(lats), np.radians(lons)
    return np.column_stack(
        (np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat))
    )


def chord_to_miles(chord):
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.clip(np.asarray(chord) / 2, 0, 1))


def miles_to_chord(miles: float) -> float:
    return float(2 * np.sin(miles / (2 * EARTH_RADIUS_MILES)))


class RouteIndex:
    """A route sampled every ``spacing`` miles, searchable by location."""

    def __init__(self, lonlat, total_miles: float, spacing: float = 0.5):
        coords = np.asarray(lonlat, dtype=float)
        vectors = unit_vectors(coords[:, 1], coords[:, 0])
        steps = chord_to_miles(np.linalg.norm(np.diff(vectors, axis=0), axis=1))
        along = np.concatenate(([0.0], np.cumsum(steps)))
        length = along[-1]
        samples = np.linspace(0, length, max(int(length / spacing) + 2, 2))
        lons = np.interp(samples, along, coords[:, 0])
        lats = np.interp(samples, along, coords[:, 1])
        # Scale so mile posts agree with the road distance the router reports.
        self.miles = samples * (total_miles / length if length else 0.0)
        self._tree = cKDTree(unit_vectors(lats, lons))

    def project(self, vectors: np.ndarray, max_miles: float):
        """Return ``(indices, route_miles, off_route_miles)`` for nearby points."""
        chords, nearest = self._tree.query(
            vectors, distance_upper_bound=miles_to_chord(max_miles)
        )
        hit = np.flatnonzero(np.isfinite(chords))
        return hit, self.miles[nearest[hit]], chord_to_miles(chords[hit])


def simplify(lonlat, tolerance: float = 0.001) -> list[list[float]]:
    """Douglas-Peucker simplification (tolerance in degrees, about 100 m)."""
    points = np.asarray(lonlat, dtype=float)
    keep = np.zeros(len(points), dtype=bool)
    keep[[0, -1]] = True
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        if last - first < 2:
            continue
        segment = points[last] - points[first]
        offsets = points[first + 1 : last] - points[first]
        length_sq = segment @ segment
        t = np.clip(offsets @ segment / length_sq, 0, 1) if length_sq else np.zeros(len(offsets))
        distances = np.linalg.norm(offsets - np.outer(t, segment), axis=1)
        worst = int(distances.argmax())
        if distances[worst] > tolerance:
            middle = first + 1 + worst
            keep[middle] = True
            stack += [(first, middle), (middle, last)]
    return np.round(points[keep], 5).tolist()
