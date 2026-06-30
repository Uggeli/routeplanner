from gtfs_load import load_feed, parse_gtfs_time
from tests.fixtures import write_tiny_gtfs, DATE

def test_parse_time_past_midnight():
    assert parse_gtfs_time("08:05:00") == 29100
    assert parse_gtfs_time("24:30:00") == 88200
    assert parse_gtfs_time("") is None

def test_loads_stops_and_routes(tmp_path):
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    assert set(feed.stops) == {"S1", "S2", "S3", "S4"}
    assert feed.routes_short["R1"] == "1"

def test_service_resolution_is_calendar_dates_driven(tmp_path):
    # calendar.txt is all-zero; only calendar_dates adds make trips appear.
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    route_ids = {p.route_id for p in feed.patterns}
    assert "R1" in route_ids and "R2" in route_ids  # S_DAY active on DATE

def test_pickup_type_excludes_boarding(tmp_path):
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    r1 = next(p for p in feed.patterns if p.route_id == "R1")
    pos_s2 = r1.stop_ids.index("S2")
    # S2 on R1 has pickup_type=1 -> not boardable
    assert (r1.pattern_id, pos_s2) not in feed.board_times
    assert (r1.pattern_id, r1.stop_ids.index("S1")) in feed.board_times

def test_previous_day_tail_restamped(tmp_path):
    # T9 runs on the previous service date with 24:30 dep -> appears today at 00:30 (1800s).
    feed = load_feed(write_tiny_gtfs(tmp_path), DATE)
    r9 = next(p for p in feed.patterns if p.route_id == "R9")
    pos_s3 = r9.stop_ids.index("S3")
    deps = [dep for dep, _ in feed.board_times[(r9.pattern_id, pos_s3)]]
    assert 1800 in deps  # 24:30 - 24:00 = 00:30

def _write_both_day_gtfs(tmp_path):
    import os, zipfile
    files = {
        "stops.txt": ("stop_id,stop_lat,stop_lon,stop_name\r\n"
                      "X,60.45,22.26,X\r\nY,60.46,22.27,Y\r\n"),
        "routes.txt": "route_id,route_short_name,route_type\r\nRB,B,3\r\n",
        "trips.txt": "route_id,service_id,trip_id,direction_id\r\nRB,S_BOTH,TB,0\r\n",
        "stop_times.txt": ("trip_id,stop_id,arrival_time,departure_time,stop_sequence,pickup_type\r\n"
                           "TB,X,25:00:00,25:00:00,1,0\r\nTB,Y,25:20:00,25:20:00,2,0\r\n"),
        "calendar.txt": ("service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\r\n"
                         "S_BOTH,0,0,0,0,0,0,0,20260101,20261231\r\n"),
        "calendar_dates.txt": ("service_id,date,exception_type\r\n"
                               "S_BOTH,20260615,1\r\nS_BOTH,20260614,1\r\n"),
    }
    path = os.path.join(str(tmp_path), "both.zip")
    with zipfile.ZipFile(path, "w") as zf:
        for n, c in files.items():
            zf.writestr(n, c)
    return path

def test_both_day_service_emits_midnight_tail(tmp_path):
    # S_BOTH runs on the target date AND the previous date; its 25:00 trip must
    # appear both as today's late run (90000) and as yesterday's re-stamped
    # early-morning tail (3600). Regression: the tail used to be dropped.
    feed = load_feed(_write_both_day_gtfs(tmp_path), "20260615")
    rb = next(p for p in feed.patterns if p.route_id == "RB")
    pos_x = rb.stop_ids.index("X")
    deps = sorted(dep for dep, _ in feed.board_times[(rb.pattern_id, pos_x)])
    assert 3600 in deps    # 25:00 of the previous service day -> 01:00 today
    assert 90000 in deps   # 25:00 of today's service day
