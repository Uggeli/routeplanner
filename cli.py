import argparse
from gtfs_load import load_feed
from walking import StraightLineWalk
from router import plan, RideLeg

def fmt(sec):
    sec = int(round(sec)) % 86400
    return f"{sec // 3600:02d}:{(sec % 3600) // 60:02d}"

def main(argv=None):
    ap = argparse.ArgumentParser(description="GTFS earliest-arrival trip planner")
    ap.add_argument("--gtfs", default="gtfs.zip")
    ap.add_argument("--olat", type=float, required=True)
    ap.add_argument("--olon", type=float, required=True)
    ap.add_argument("--dlat", type=float, required=True)
    ap.add_argument("--dlon", type=float, required=True)
    ap.add_argument("--date", required=True, help="YYYYMMDD")
    ap.add_argument("--time", required=True, help="HH:MM")
    ap.add_argument("--max-walk-m", type=float, default=400.0)
    args = ap.parse_args(argv)

    hh, mm = args.time.split(":")
    depart = int(hh) * 3600 + int(mm) * 60
    feed = load_feed(args.gtfs, args.date)
    walk = StraightLineWalk(feed.stops)
    j = plan(feed, walk, (args.olat, args.olon), (args.dlat, args.dlon),
             depart, max_walk_s=args.max_walk_m / walk.walk_speed)
    if j is None:
        print("No route found.")
        return 1
    for leg in j.legs:
        if isinstance(leg, RideLeg):
            print(f"  board {leg.route} at {leg.board_stop} {fmt(leg.board_time)} "
                  f"-> ride to {leg.alight_stop} {fmt(leg.alight_time)}")
        else:
            print(f"  walk {leg.duration / 60:.0f} min ({leg.frm} -> {leg.to})")
    print(f"Arrive {fmt(j.arrival_time)} (total {j.duration / 60:.0f} min)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
