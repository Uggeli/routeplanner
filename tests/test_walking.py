from gtfs_load import Stop
from walking import StraightLineWalk

def _stops():
    return {
        "A": Stop("A", 60.4500, 22.2600, "A"),
        "B": Stop("B", 60.4502, 22.2600, "B"),   # ~22 m north of A
        "C": Stop("C", 60.4700, 22.3000, "C"),   # ~2.5 km away
    }

def test_nearby_includes_close_excludes_far():
    w = StraightLineWalk(_stops())
    got = dict(w.nearby(60.4500, 22.2600, max_walk_s=300))  # 300 s * 1.4 = 420 m
    assert "A" in got and "B" in got
    assert "C" not in got
    assert got["A"] == 0.0

def test_walk_time_matches_distance_over_speed():
    w = StraightLineWalk(_stops())
    t = w.walk_time("A", "B")
    assert 10 < t < 25  # ~22 m / 1.4 m/s ~ 16 s

def test_nearby_finds_east_stop_across_two_grid_cells():
    # At ~60.45 N a longitude cell is only ~half as wide as a latitude cell,
    # so a stop ~350 m due east sits 2 grid cells over. The grid range must
    # reach it (regression: longitude range used latitude meters).
    stops = {
        "O": Stop("O", 60.4500, 22.2649, "O"),
        "E": Stop("E", 60.4500, 22.271297, "E"),  # ~350 m due east, well inside 420 m
    }
    w = StraightLineWalk(stops)
    got = dict(w.nearby(60.4500, 22.2649, max_walk_s=300))  # 420 m radius
    assert "E" in got
