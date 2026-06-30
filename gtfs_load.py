import csv
import io
import zipfile
import datetime
from dataclasses import dataclass

DAY = 86400

@dataclass(frozen=True)
class Stop:
    stop_id: str
    lat: float
    lon: float
    name: str

@dataclass
class Trip:
    trip_id: str
    times: tuple  # tuple[(arr|None, dep|None)] aligned to Pattern.stop_ids

@dataclass
class Pattern:
    pattern_id: int
    route_id: str
    stop_ids: tuple
    trips: list

@dataclass
class Feed:
    stops: dict
    patterns: list
    boardings: dict      # stop_id -> [(pattern_id, pos)]
    board_times: dict    # (pattern_id, pos) -> sorted [(dep, trip_index)]
    routes_short: dict   # route_id -> short_name

def parse_gtfs_time(s):
    s = s.strip()
    if not s:
        return None
    h, m, sec = s.split(":")
    return int(h) * 3600 + int(m) * 60 + int(sec)

def _read(zf, name):
    with zf.open(name) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, "utf-8-sig")))

def _active_services(calendar, caldates, date_str):
    d = datetime.datetime.strptime(date_str, "%Y%m%d").date()
    names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    wd = names[d.weekday()]
    active = set()
    for r in calendar:
        if r.get("start_date", "") <= date_str <= r.get("end_date", "") and r.get(wd) == "1":
            active.add(r["service_id"])
    for r in caldates:
        if r["date"] == date_str:
            if r["exception_type"] == "1":
                active.add(r["service_id"])
            elif r["exception_type"] == "2":
                active.discard(r["service_id"])
    return active

def load_feed(zip_path, service_date):
    if isinstance(service_date, datetime.date):
        date_str = service_date.strftime("%Y%m%d")
    else:
        date_str = str(service_date)
    prev_str = (datetime.datetime.strptime(date_str, "%Y%m%d").date()
                - datetime.timedelta(days=1)).strftime("%Y%m%d")

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        stops_rows = _read(zf, "stops.txt")
        routes_rows = _read(zf, "routes.txt")
        trips_rows = _read(zf, "trips.txt")
        calendar = _read(zf, "calendar.txt") if "calendar.txt" in names else []
        caldates = _read(zf, "calendar_dates.txt") if "calendar_dates.txt" in names else []

        active = _active_services(calendar, caldates, date_str)
        prev_active = _active_services(calendar, caldates, prev_str)
        trip_service = {r["trip_id"]: r["service_id"] for r in trips_rows}
        trip_route = {r["trip_id"]: r["route_id"] for r in trips_rows}
        keep = {tid for tid, svc in trip_service.items() if svc in active or svc in prev_active}

        st = {}  # trip_id -> [(seq, stop_id, arr, dep, pickup)]
        with zf.open("stop_times.txt") as f:
            for row in csv.DictReader(io.TextIOWrapper(f, "utf-8-sig")):
                tid = row["trip_id"]
                if tid not in keep:
                    continue
                st.setdefault(tid, []).append((
                    int(row["stop_sequence"]),
                    row["stop_id"],
                    parse_gtfs_time(row.get("arrival_time", "")),
                    parse_gtfs_time(row.get("departure_time", "")),
                    (row.get("pickup_type", "") or "0"),
                ))

    stops = {r["stop_id"]: Stop(r["stop_id"], float(r["stop_lat"]),
                                float(r["stop_lon"]), r.get("stop_name", "")) for r in stops_rows}
    routes_short = {r["route_id"]: (r.get("route_short_name") or r["route_id"]) for r in routes_rows}

    pat_index = {}
    patterns = []
    board_acc = {}

    for tid, rows in st.items():
        rows.sort(key=lambda x: x[0])
        stop_ids = tuple(r[1] for r in rows)
        rid = trip_route.get(tid, "")
        svc = trip_service.get(tid, "")
        # A service active on BOTH the target date and the previous date emits
        # twice: once for today (offset 0) and once for the previous day's
        # past-midnight tail (offset -DAY), which lands in this morning. Emitting
        # them independently is required, or both-day services lose their tail.
        offsets = []
        if svc in active:
            offsets.append(0)
        if svc in prev_active:
            maxdep = max((r[3] for r in rows if r[3] is not None), default=None)
            if maxdep is not None and maxdep >= DAY:
                offsets.append(-DAY)
        if not offsets:
            continue
        pickups = tuple(r[4] for r in rows)
        key = (rid, stop_ids)
        pid = pat_index.get(key)
        if pid is None:
            pid = len(patterns)
            pat_index[key] = pid
            patterns.append(Pattern(pid, rid, stop_ids, []))
        p = patterns[pid]
        for offset in offsets:
            times = tuple(((r[2] + offset if r[2] is not None else None),
                           (r[3] + offset if r[3] is not None else None)) for r in rows)
            trip_index = len(p.trips)
            p.trips.append(Trip(tid, times))
            for pos in range(len(stop_ids)):
                dep = times[pos][1]
                if dep is None or pickups[pos] == "1":
                    continue
                board_acc.setdefault((pid, pos), []).append((dep, trip_index))

    board_times = {}
    boardings = {}
    for (pid, pos), lst in board_acc.items():
        lst.sort()
        board_times[(pid, pos)] = lst
        sid = patterns[pid].stop_ids[pos]
        boardings.setdefault(sid, []).append((pid, pos))

    return Feed(stops, patterns, boardings, board_times, routes_short)
