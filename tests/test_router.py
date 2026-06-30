from gtfs_load import load_feed
from walking import StraightLineWalk
from router import plan, _search, RideLeg, WalkLeg
from coarse import build_heuristic
from tests.fixtures import write_tiny_gtfs, DATE, S1, S3, S4

def _setup(tmp_path):
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    return feed, StraightLineWalk(feed.stops)

def test_single_ride(tmp_path):
    feed, walk = _setup(tmp_path)
    j = plan(feed, walk, S1, S3, depart_sec=28500, max_walk_s=300)  # 07:55
    assert j is not None
    rides = [l for l in j.legs if isinstance(l, RideLeg)]
    assert len(rides) == 1
    assert rides[0].route == "1"
    assert rides[0].board_stop == "S1" and rides[0].alight_stop == "S3"
    assert rides[0].alight_time == 29520           # 08:12
    assert j.arrival_time == 29520

def test_one_transfer(tmp_path):
    feed, walk = _setup(tmp_path)
    j = plan(feed, walk, S1, S4, depart_sec=28500, max_walk_s=300)
    assert j is not None
    rides = [l for l in j.legs if isinstance(l, RideLeg)]
    assert [r.route for r in rides] == ["1", "2"]
    assert j.arrival_time == 30000                 # 08:20

def test_walk_only(tmp_path):
    feed, walk = _setup(tmp_path)
    dest = (S1[0] + 0.00005, S1[1] + 0.00035)      # ~20 m from S1
    j = plan(feed, walk, S1, dest, depart_sec=28500, max_walk_s=300)
    assert j is not None
    assert len(j.legs) == 1 and isinstance(j.legs[0], WalkLeg)

def test_unreachable_returns_none(tmp_path):
    feed, walk = _setup(tmp_path)
    origin = (61.5, 25.0)                           # nowhere near any stop
    dest = (62.0, 26.0)                             # ~100 km away, not walkable
    j = plan(feed, walk, origin, dest, depart_sec=28500, max_walk_s=300)
    assert j is None

def test_optimality_matches_zero_heuristic(tmp_path):
    feed, walk = _setup(tmp_path)
    zero = {sid: 0.0 for sid in feed.stops}
    opt = _search(feed, walk, walk.adjacency(300), S1, S4, 28500, zero, 300, 90)
    j = plan(feed, walk, S1, S4, depart_sec=28500, max_walk_s=300)
    assert opt is not None and j is not None
    assert opt.arrival_time == j.arrival_time

def test_first_boarding_not_charged_transfer_penalty(tmp_path):
    # Arrive at S1 at 07:59:29; bus T1 departs 08:00:00 (31 s later, < MIN_TRANSFER).
    # The first boarding from the origin walk must NOT be charged the penalty,
    # so the bus is catchable and we still arrive S3 at 08:12.
    feed, walk = _setup(tmp_path)
    j = plan(feed, walk, S1, S3, depart_sec=28769, max_walk_s=300, min_transfer_s=90)
    assert j is not None
    assert j.arrival_time == 29520

def test_transfer_still_charges_penalty(tmp_path):
    # The S1->S2->S4 transfer at S2 (arrive 08:05, bus 2 departs 08:08 = 180 s)
    # is comfortably above MIN_TRANSFER, so the two-bus journey still resolves.
    feed, walk = _setup(tmp_path)
    j = plan(feed, walk, S1, S4, depart_sec=28500, max_walk_s=300, min_transfer_s=90)
    assert j is not None and j.arrival_time == 30000
