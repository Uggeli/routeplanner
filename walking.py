import math
from geo import haversine

class StraightLineWalk:
    CELL = 0.005  # degrees (~555 m of latitude)

    def __init__(self, stops, walk_speed=1.4):
        self.stops = stops
        self.walk_speed = walk_speed
        self.grid = {}
        for s in stops.values():
            self.grid.setdefault(self._key(s.lat, s.lon), []).append(s)

    def _key(self, lat, lon):
        return (int(lat / self.CELL), int(lon / self.CELL))

    def nearby(self, lat, lon, max_walk_s):
        max_d = max_walk_s * self.walk_speed
        ci, cj = self._key(lat, lon)
        # Latitude cells are ~111 km/deg; longitude cells shrink by cos(lat),
        # so the east-west range must reach more cells than the north-south one.
        rng_i = int(max_d / (self.CELL * 111_000)) + 1
        cos_lat = max(math.cos(math.radians(lat)), 1e-6)
        rng_j = int(max_d / (self.CELL * 111_000 * cos_lat)) + 1
        out = []
        for di in range(-rng_i, rng_i + 1):
            for dj in range(-rng_j, rng_j + 1):
                for s in self.grid.get((ci + di, cj + dj), ()):
                    d = haversine(lat, lon, s.lat, s.lon)
                    if d <= max_d:
                        out.append((s.stop_id, d / self.walk_speed))
        return out

    def walk_time(self, a, b):
        sa, sb = self.stops[a], self.stops[b]
        return haversine(sa.lat, sa.lon, sb.lat, sb.lon) / self.walk_speed
