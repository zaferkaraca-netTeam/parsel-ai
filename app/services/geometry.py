import math
from typing import Any

from shapely.geometry import shape
from shapely.ops import transform

EARTH_RADIUS = 6378137.0


def parcel_shape(parcel: dict[str, Any]):
    return shape(parcel["geometry"])


def _projector(lat0: float, lon0: float):
    def project(x: float, y: float, z: float | None = None):
        mx = math.radians(x - lon0) * EARTH_RADIUS * math.cos(math.radians(lat0))
        my = math.radians(y - lat0) * EARTH_RADIUS
        return mx, my

    return project


def _outer_ring(geom) -> list[list[float]]:
    if geom.geom_type == "Polygon":
        return [[float(x), float(y)] for x, y in geom.exterior.coords]
    if geom.geom_type == "MultiPolygon":
        largest = max(geom.geoms, key=lambda item: item.area)
        return [[float(x), float(y)] for x, y in largest.exterior.coords]
    return []


def summary(parcel: dict[str, Any]) -> dict[str, Any]:
    geom = parcel_shape(parcel)
    centroid = geom.centroid
    project = _projector(centroid.y, centroid.x)
    metric = transform(project, geom)
    ring = _outer_ring(geom)
    minx, miny, maxx, maxy = geom.bounds
    return {
        "center": {"lat": centroid.y, "lon": centroid.x},
        "bounds": {"west": minx, "south": miny, "east": maxx, "north": maxy},
        "area_m2": round(float(metric.area), 2),
        "area_dekar": round(float(metric.area) / 1000.0, 3),
        "perimeter_m": round(float(metric.length), 2),
        "vertex_count": max(0, len(ring) - 1),
        "ring": ring,
        "metric_geometry": metric,
    }


def simplified_ring(parcel: dict[str, Any], tolerance_m: float = 1.5) -> list[list[float]]:
    geom = parcel_shape(parcel)
    centroid = geom.centroid
    project = _projector(centroid.y, centroid.x)
    inverse = _projector(centroid.y, centroid.x)
    metric = transform(project, geom)
    simplified = metric.simplify(tolerance_m, preserve_topology=True)
    inverse_project = lambda x, y, z=None: (
        centroid.x + math.degrees(x / (EARTH_RADIUS * math.cos(math.radians(centroid.y)))),
        centroid.y + math.degrees(y / EARTH_RADIUS),
    )
    back = transform(inverse_project, simplified)
    return _outer_ring(back)


def path_points(parcel: dict[str, Any], max_points: int = 110) -> list[tuple[float, float]]:
    ring = simplified_ring(parcel)
    if len(ring) > max_points:
        step = max(1, len(ring) // max_points)
        ring = ring[::step]
    if ring and ring[0] != ring[-1]:
        ring.append(ring[0])
    return [(float(lat), float(lon)) for lon, lat in ring]


def scale_bar_meters(area_m2: float) -> int:
    if area_m2 > 100000:
        return 500
    if area_m2 > 20000:
        return 200
    if area_m2 > 5000:
        return 100
    if area_m2 > 1000:
        return 50
    return 20
