import argparse
import random
import time
import resource
import statistics
from gtfs_load import load_feed
from walking import StraightLineWalk
from planner import Planner
from router import _search


def _percentile(sorted_vals, p):
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def gen_queries(feed, n, seed=0):
    """Reproducible random queries: two distinct real stops + a daytime depart."""
    rnd = random.Random(seed)
    stops = list(feed.stops.values())
    out = []
    for _ in range(n):
        a = rnd.choice(stops)
        b = rnd.choice(stops)
        depart = rnd.randint(6 * 3600, 22 * 3600)
        out.append(((a.lat, a.lon), (b.lat, b.lon), depart))
    return out


def run(planner, queries):
    h_ms, s_ms, total_ms, found = [], [], [], 0
    for o, d, dep in queries:
        t0 = time.perf_counter()
        h = planner.bounds(d)
        t1 = time.perf_counter()
        j = _search(planner.feed, planner.walk, planner.walk_adj, o, d, dep, h,
                    planner.max_walk_s, 90)
        t2 = time.perf_counter()
        h_ms.append((t1 - t0) * 1000)
        s_ms.append((t2 - t1) * 1000)
        total_ms.append((t2 - t0) * 1000)
        if j is not None:
            found += 1
    return h_ms, s_ms, total_ms, found


def report(name, h_ms, s_ms, total_ms, found, n, build_ms):
    tot = sorted(total_ms)
    qps = n / (sum(total_ms) / 1000.0)
    print(f"\n=== heuristic={name}  (one-time graph build: {build_ms:.0f} ms) ===")
    print(f"  throughput   {qps:8.1f} queries/sec/core")
    print(f"  latency ms   p50={_percentile(tot,0.50):.2f}  p95={_percentile(tot,0.95):.2f}  "
          f"p99={_percentile(tot,0.99):.2f}  max={tot[-1]:.2f}")
    print(f"  split ms     heuristic={statistics.mean(h_ms):.2f}  search={statistics.mean(s_ms):.2f}")
    print(f"  found        {found}/{n} ({100 * found / n:.0f}%)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Throughput baseline for the route planner")
    ap.add_argument("--gtfs", default="gtfs.zip")
    ap.add_argument("--date", required=True, help="YYYYMMDD")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--max-walk-m", type=float, default=800.0)
    ap.add_argument("--heuristic", choices=["graph", "crowflies", "both"], default="both")
    args = ap.parse_args(argv)

    t0 = time.perf_counter()
    feed = load_feed(args.gtfs, args.date)
    load_ms = (time.perf_counter() - t0) * 1000
    walk = StraightLineWalk(feed.stops)
    max_walk_s = args.max_walk_m / walk.walk_speed
    rss_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0  # KB->MB (Linux)

    print(f"feed: {len(feed.stops)} stops, {len(feed.patterns)} patterns")
    print(f"load_feed: {load_ms:.0f} ms (one-time)   peak RSS: {rss_mb:.0f} MB")

    queries = gen_queries(feed, args.n)
    modes = ["graph", "crowflies"] if args.heuristic == "both" else [args.heuristic]
    for mode in modes:
        t0 = time.perf_counter()
        planner = Planner(feed, walk, max_walk_s, heuristic=mode)
        build_ms = (time.perf_counter() - t0) * 1000
        h_ms, s_ms, total_ms, found = run(planner, queries)
        report(mode, h_ms, s_ms, total_ms, found, args.n, build_ms)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
