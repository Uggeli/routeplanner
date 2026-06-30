import os
import zipfile, csv, io, collections
import pytest
from gtfs_load import load_feed
from walking import StraightLineWalk
from router import plan
from cli import fmt, main
from tests.fixtures import write_tiny_gtfs, DATE, S1, S3

def test_fmt_wraps_past_midnight():
    assert fmt(29520) == "08:12"
    assert fmt(90000) == "01:00"   # 25:00 -> 01:00

def test_main_prints_journey(tmp_path, capsys):
    z = write_tiny_gtfs(tmp_path)
    rc = main(["--gtfs", z, "--date", DATE, "--time", "07:55",
               "--olat", str(S1[0]), "--olon", str(S1[1]),
               "--dlat", str(S3[0]), "--dlon", str(S3[1])])
    out = capsys.readouterr().out
    assert rc == 0
    assert "board 1" in out and "Arrive 08:12" in out

@pytest.mark.skipif(not os.path.exists("gtfs.zip"), reason="real feed not present")
def test_smoke_real_feed():
    with zipfile.ZipFile("gtfs.zip") as zf:
        with zf.open("calendar_dates.txt") as f:
            rows = list(csv.DictReader(io.TextIOWrapper(f, "utf-8-sig")))
    date = collections.Counter(r["date"] for r in rows).most_common(1)[0][0]
    feed = load_feed("gtfs.zip", date)
    assert feed.stops and feed.patterns
    walk = StraightLineWalk(feed.stops)
    items = list(feed.stops.values())
    a, b = items[0], items[len(items) // 2]
    j = plan(feed, walk, (a.lat, a.lon), (b.lat, b.lon), 8 * 3600, max_walk_s=400 / 1.4)
    assert j is None or hasattr(j, "arrival_time")
