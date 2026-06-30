import heapq
from dataclasses import dataclass
from geo import haversine


@dataclass
class HeuristicGraph:
    radj: dict  # radj[v] = [(u, w), ...] : forward edge u->v weight w (best-case). Static.


def build_graph(feed, walk, max_walk_s):
    """Static reverse-adjacency for the guide heuristic: best-case ride edges
    (min segment time per pattern position) + symmetric walk edges. Build once."""
    radj = {}

    def add_fwd(u, v, w):
        radj.setdefault(v, []).append((u, w))

    # best-case ride edges (min segment time over a pattern's trips)
    for p in feed.patterns:
        n = len(p.stop_ids)
        for i in range(n - 1):
            best = None
            for t in p.trips:
                dep_i = t.times[i][1]
                arr_j = t.times[i + 1][0]
                if dep_i is None or arr_j is None:
                    continue
                seg = arr_j - dep_i
                if seg >= 0 and (best is None or seg < best):
                    best = seg
            if best is not None:
                add_fwd(p.stop_ids[i], p.stop_ids[i + 1], best)

    # symmetric walk edges between nearby stops
    for sid, s in feed.stops.items():
        for osid, wsec in walk.nearby(s.lat, s.lon, max_walk_s):
            if osid != sid:
                add_fwd(sid, osid, wsec)
                add_fwd(osid, sid, wsec)

    return HeuristicGraph(radj)


def lower_bounds(graph, feed, walk, dest, max_walk_s, vmax):
    """Per-query backward Dijkstra over the static graph, seeded from stops near
    `dest`; haversine/vmax fallback for stops the graph never reaches."""
    radj = graph.radj
    dist = {}
    pq = []
    for sid, wsec in walk.nearby(dest[0], dest[1], max_walk_s):
        if wsec < dist.get(sid, float("inf")):
            dist[sid] = wsec
            heapq.heappush(pq, (wsec, sid))

    while pq:
        d, v = heapq.heappop(pq)
        if d > dist.get(v, float("inf")):
            continue
        for u, w in radj.get(v, ()):
            nd = d + w
            if nd < dist.get(u, float("inf")):
                dist[u] = nd
                heapq.heappush(pq, (nd, u))

    h = {}
    for sid, s in feed.stops.items():
        if sid in dist:
            h[sid] = dist[sid]
        else:
            h[sid] = haversine(s.lat, s.lon, dest[0], dest[1]) / vmax
    return h


def crowflies_bounds(feed, dest, vmax):
    """Cheap, graph-free admissible+consistent lower bound: straight-line / vmax."""
    dlat, dlon = dest[0], dest[1]
    return {sid: haversine(s.lat, s.lon, dlat, dlon) / vmax
            for sid, s in feed.stops.items()}


def build_heuristic(feed, walk, dest, max_walk_s, vmax):
    """Behavior-preserving wrapper: static graph then per-query bounds."""
    graph = build_graph(feed, walk, max_walk_s)
    return lower_bounds(graph, feed, walk, dest, max_walk_s, vmax)
