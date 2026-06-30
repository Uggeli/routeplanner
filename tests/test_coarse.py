from gtfs_load import load_feed
from walking import StraightLineWalk
from coarse import build_heuristic, build_graph, lower_bounds, crowflies_bounds
from tests.fixtures import write_tiny_gtfs, DATE, S3, S4

def test_heuristic_is_admissible_and_finite(tmp_path):
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    walk = StraightLineWalk(feed.stops)
    h = build_heuristic(feed, walk, S4, max_walk_s=300, vmax=30.0)
    # Every stop has a finite lower bound.
    for sid in feed.stops:
        assert h[sid] >= 0 and h[sid] < float("inf")
    # S3 -> S4 best case (R9 segment 24:30->25:00 = 1800 s) bounds h[S3] from above.
    assert h["S3"] <= 1800 + 1
    # A stop at the destination is ~0.
    assert h["S4"] <= 1.0

def test_consistency_over_edges(tmp_path):
    # h[u] <= weight(u->v) + h[v] for the R9 ride edge S3->S4.
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    walk = StraightLineWalk(feed.stops)
    h = build_heuristic(feed, walk, S4, max_walk_s=300, vmax=30.0)
    assert h["S3"] <= 1800 + h["S4"] + 1e-6

def test_split_matches_wrapper(tmp_path):
    # lower_bounds(build_graph(...)) is exactly what build_heuristic returns.
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    walk = StraightLineWalk(feed.stops)
    g = build_graph(feed, walk, 300)
    split = lower_bounds(g, feed, walk, S4, 300, 30.0)
    wrapped = build_heuristic(feed, walk, S4, max_walk_s=300, vmax=30.0)
    assert split == wrapped

def test_crowflies_is_admissible(tmp_path):
    # crow-flies / vmax never exceeds the (sharper) graph lower bound anywhere.
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    walk = StraightLineWalk(feed.stops)
    crow = crowflies_bounds(feed, S4, 30.0)
    graph = lower_bounds(build_graph(feed, walk, 300), feed, walk, S4, 300, 30.0)
    for sid in feed.stops:
        assert crow[sid] <= graph[sid] + 1e-6
