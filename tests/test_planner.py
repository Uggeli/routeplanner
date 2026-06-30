from gtfs_load import load_feed
from walking import StraightLineWalk
from router import plan
from planner import Planner
from tests.fixtures import write_tiny_gtfs, DATE, S1, S4

def _setup(tmp_path):
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    return feed, StraightLineWalk(feed.stops)

def test_planner_graph_matches_module_plan(tmp_path):
    feed, walk = _setup(tmp_path)
    p = Planner(feed, walk, max_walk_s=300, heuristic="graph")
    a = p.plan(S1, S4, 28500)
    b = plan(feed, walk, S1, S4, depart_sec=28500, max_walk_s=300)
    assert a is not None and b is not None
    assert a.arrival_time == b.arrival_time
    assert [type(l).__name__ for l in a.legs] == [type(l).__name__ for l in b.legs]

def test_planner_crowflies_is_also_optimal(tmp_path):
    feed, walk = _setup(tmp_path)
    g = Planner(feed, walk, max_walk_s=300, heuristic="graph")
    c = Planner(feed, walk, max_walk_s=300, heuristic="crowflies")
    # Both heuristics are admissible+consistent, so both yield optimal arrival.
    assert g.plan(S1, S4, 28500).arrival_time == 30000
    assert c.plan(S1, S4, 28500).arrival_time == 30000

def test_planner_rejects_bad_heuristic(tmp_path):
    feed, walk = _setup(tmp_path)
    try:
        Planner(feed, walk, max_walk_s=300, heuristic="nope")
        assert False, "expected ValueError"
    except ValueError:
        pass
