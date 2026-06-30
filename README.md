# routeplanner

A from-scratch, **provably-optimal earliest-arrival** public-transit trip planner built over a
[GTFS](https://gtfs.org/) feed — pure Python 3.9, **standard library only**.

It is built as a *platform for experimenting with routing ideas*, so the priority is a structure
that is easy to reason about and easy to modify (change what you optimize for by editing edge
costs or adding a layer) rather than raw speed. v1 is the correct, optimal baseline against which
later soft-pruning / hierarchical experiments can be measured.

The bundled target is the **Turku / FÖLI** feed (~3,600 stops, buses + 2 ferries), but the loader
implements the standard GTFS service-resolution rules, so any GTFS zip should work.

---

## Quick start

The feed (`gtfs.zip`) is **not** checked in — drop your own GTFS zip in the project root (or pass
`--gtfs <path>`). Then plan a trip by origin/destination coordinates, date, and departure time:

```bash
python3 cli.py --gtfs gtfs.zip --date 20260813 --time 08:00 \
    --olat 60.434972 --olon 22.219658 \
    --dlat 60.444185 --dlon 22.252326 \
    --max-walk-m 600
```

```
  walk 0 min (origin -> 1)
  board 1 at 1 08:06 -> ride to 10 08:15
  walk 0 min (10 -> dest)
Arrive 08:15 (total 15 min)
```

No external dependencies — if you have Python 3.9+ you can run it.

---

## How it works

The classic **time-expanded layered-graph** model, searched with **pattern-level A\***. Three
conceptual levels are joined by time-gated transitions:

- **Walking** — each stop is linked to nearby stops; the origin and destination join here too.
- **Riding** — each trip is a chronological chain of `(stop, arrival, departure)`.
- **Board / alight** — vertical, time-gated transitions between walking and a trip at a stop.

A few design decisions are load-bearing:

- **Patterns are the scan unit, not `route_id`.** A single route mixes trips with different stop
  sequences (branches, short-turns). The loader groups trips into *patterns* — the maximal set of
  trips sharing an identical ordered stop sequence — and the search scans patterns, so
  branch-only stops are never silently skipped.
- **Lazy minute-slices.** "Board pattern P at stop S" is one move that fans out to every
  downstream stop you could alight at. We never materialize a node per `(stop, minute)`; instead
  each `(pattern, position)` keeps its trips' departures **sorted**, and reaching `S` at time `T`
  we binary-search the earliest catchable trip.
- **Single-criterion dominance.** Keep `best[stop]` = earliest arrival seen and discard anything
  that doesn't beat it. This is safe *only* for earliest-arrival with free FIFO waiting — multi-
  criteria objectives (transfers, comfort) would break it and need Pareto labels.
- **The guide heuristic.** A backward Dijkstra from the destination over a *best-case* graph
  (minimum ride-segment times + walk edges) gives a lower bound `h[stop]` on remaining travel
  time. Because dominance never reopens a settled stop, this heuristic must be **consistent**, not
  merely admissible — which is why the guide's edge set must include *every* move the fine search
  can make (ride **and** walk). v1 uses it purely to guide — **nothing is pruned** — so the result
  is the optimal earliest arrival. A cheaper crow-flies bound (`distance / vmax`) is also
  consistent and available as a fallback.

**Boarding rules:** stops flagged `pickup_type=1` are excluded from that pattern's boarding index
(you may ride through and alight, but not board). A `MIN_TRANSFER` (default 90 s) is charged on
every board after a ride, modeling time-to-platform.

**Midnight handling:** loading a service date also pulls in the *previous* date's past-midnight
tail (GTFS times of `24:00:00`–`28:00:00`), re-stamped by `-86400 s`, so early-morning trips that
"belong" to yesterday's service still appear.

---

## Benchmarking

`bench.py` loads the feed once, builds a reusable `Planner`, and fires many reproducible random
queries — reporting throughput, latency percentiles, the heuristic-vs-search split, and peak RSS.
This is the single-core baseline a future port (C#/Rust + bit-packed layout) would be measured
against.

```bash
python3 bench.py --gtfs gtfs.zip --date 20260813 --n 1000 --heuristic both
```

```
feed: 3647 stops, 383 patterns
load_feed: 2255 ms (one-time)   peak RSS: 156 MB

=== heuristic=graph  (one-time graph build: 284 ms) ===
  throughput       15.9 queries/sec/core
  latency ms   p50=50.74  p95=144.32  p99=194.94  max=214.38
  split ms     heuristic=26.17  search=36.72
  found        814/1000 (81%)

=== heuristic=crowflies  (one-time graph build: 123 ms) ===
  throughput       20.3 queries/sec/core
  latency ms   p50=41.26  p95=132.06  p99=167.33  max=181.08
  split ms     heuristic=2.45  search=46.78
  found        814/1000 (81%)
```

(Numbers from one machine; yours will differ. The `graph` guide spends more time building a sharp
bound per query; `crowflies` is cheaper per query but explores more during the search.)

---

## Project layout

| File           | Responsibility |
|----------------|----------------|
| `geo.py`       | `haversine` great-circle distance (meters). |
| `gtfs_load.py` | Parse the GTFS zip → in-memory `Feed`: stops, **patterns**, sorted boarding departures, service-date resolution, midnight tail. |
| `walking.py`   | `StraightLineWalk` — grid-indexed `nearby()` / `walk_time()`. Pluggable; real OSM footpaths can slot in behind the same interface. |
| `coarse.py`    | The guide heuristic: `build_graph` (static, once) + `lower_bounds` (per-query backward Dijkstra), plus the `crowflies_bounds` fallback. |
| `router.py`    | Pattern-level A\* search + journey reconstruction. Public `plan(...)`. |
| `planner.py`   | `Planner` — holds the feed, walk index, and static heuristic graph in RAM and answers queries without rebuilding statics (the handle a server would reuse). |
| `cli.py`       | `argparse` entry point; pretty-prints the itinerary. |
| `bench.py`     | Throughput / latency / memory benchmark harness. |
| `tests/`       | `pytest` suite (one file per module) + a tiny synthetic GTFS fixture. |

### Public API

```python
from gtfs_load import load_feed
from walking import StraightLineWalk
from planner import Planner

feed = load_feed("gtfs.zip", "20260813")
walk = StraightLineWalk(feed.stops)
planner = Planner(feed, walk, max_walk_s=600 / walk.walk_speed, heuristic="graph")

journey = planner.plan(origin=(60.4350, 22.2197), dest=(60.4442, 22.2523),
                       depart_sec=8 * 3600)
# journey.legs -> [WalkLeg | RideLeg, ...]; .arrival_time; .duration
```

A `Journey` is an ordered list of `WalkLeg(frm, to, duration)` and
`RideLeg(route, board_stop, board_time, alight_stop, alight_time)`, plus total `duration` and
`arrival_time`. `plan(...)` returns `None` when no route is found.

---

## Tests

```bash
python3 -m pytest -q
```

The suite (29 tests) covers GTFS parsing (calendar_dates-driven services, `pickup_type`,
past-midnight re-stamping), pattern grouping, the walk index, heuristic admissibility &
consistency, the router (single ride / one transfer / walk-only / unreachable), an **optimality
check** (guide-A\* result equals a zero-heuristic Dijkstra optimum), and a benchmark smoke test. A
real-feed smoke test runs only if `gtfs.zip` is present.

---

## Scope

**In v1:** single origin→destination, earliest arrival, one service date (+ previous-day
after-midnight tail), pattern-level expansion with sorted-departure binary search, single-criterion
dominance, `pickup_type` boarding exclusion, minimum transfer time, straight-line walking, the
consistent guide heuristic (optimal — no pruning), CLI output, and the benchmark harness.

**Future / out of scope:** hierarchical soft-pruning + candidate-route sets (the experiment this
baseline exists for); real OSM footpath routing; multi-criteria objectives (transfers / comfort /
reliability, which break single-criterion dominance); real-time delays; range / "leave anytime"
queries; and any port to a faster language or bit-packed data layout.

---

## Requirements

Python 3.9+ and a GTFS feed. No third-party packages for the app; `pytest` only for the tests.
