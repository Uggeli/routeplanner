import heapq
import bisect
from dataclasses import dataclass
from geo import haversine
from coarse import build_heuristic

@dataclass
class WalkLeg:
    frm: str
    to: str
    duration: float

@dataclass
class RideLeg:
    route: str
    board_stop: str
    board_time: int
    alight_stop: str
    alight_time: int

@dataclass
class Journey:
    legs: list
    arrival_time: int
    duration: float

def plan(feed, walk, origin, dest, depart_sec, max_walk_s=300, min_transfer_s=90, vmax=30.0):
    h = build_heuristic(feed, walk, dest, max_walk_s, vmax)
    walk_adj = walk.adjacency(max_walk_s)
    return _search(feed, walk, walk_adj, origin, dest, depart_sec, h, max_walk_s, min_transfer_s)

def _search(feed, walk, walk_adj, origin, dest, depart_sec, h, max_walk_s, min_transfer_s):
    INF = float("inf")
    # State = (stop_id, boarded): `boarded` is True once the path has ridden any
    # vehicle. MIN_TRANSFER is charged only to boards from a boarded state (real
    # transfers); the first boarding from the origin walk is exempt.
    best = {}     # (stop_id, boarded) -> earliest arrival
    parent = {}   # (stop_id, boarded) -> (prev_key|None, move, route_name, board_stop, board_time)
    pq = []

    def push(stop_id, arr, boarded, par):
        key = (stop_id, boarded)
        if arr < best.get(key, INF):
            best[key] = arr
            parent[key] = par
            heapq.heappush(pq, (arr + h.get(stop_id, 0.0), arr, stop_id, boarded))

    for sid, wsec in walk.nearby(origin[0], origin[1], max_walk_s):
        push(sid, depart_sec + wsec, False, (None, "walk", None, None, None))

    direct = haversine(origin[0], origin[1], dest[0], dest[1])
    best_dest = INF
    best_dest_from = None
    if direct <= max_walk_s * walk.walk_speed:
        best_dest = depart_sec + direct / walk.walk_speed  # pure walk

    dest_walk = {sid: ws for sid, ws in walk.nearby(dest[0], dest[1], max_walk_s)}

    while pq:
        f, arr, s, boarded = heapq.heappop(pq)
        key = (s, boarded)
        if arr > best.get(key, INF):
            continue
        if f >= best_dest:
            break
        if s in dest_walk:
            cand = arr + dest_walk[s]
            if cand < best_dest:
                best_dest = cand
                best_dest_from = key
        # board every boardable pattern at s; transfer penalty only after a ride
        buffer = min_transfer_s if boarded else 0
        for pid, pos in feed.boardings.get(s, ()):
            bt = feed.board_times.get((pid, pos))
            if not bt:
                continue
            idx = bisect.bisect_left(bt, (arr + buffer, -1))
            if idx >= len(bt):
                continue
            dep, trip_index = bt[idx]
            p = feed.patterns[pid]
            trip = p.trips[trip_index]
            route_name = feed.routes_short.get(p.route_id, p.route_id)
            for k in range(pos + 1, len(p.stop_ids)):
                arr_k = trip.times[k][0]
                if arr_k is None:
                    continue
                push(p.stop_ids[k], arr_k, True, (key, "ride", route_name, s, dep))
        # walk to nearby stops via precomputed adjacency (preserves boarded flag)
        for osid, wsec in walk_adj.get(s, ()):
            push(osid, arr + wsec, boarded, (key, "walk", None, None, None))

    if best_dest == INF:
        return None

    legs = []
    if best_dest_from is None:
        legs.append(WalkLeg("origin", "dest", direct / walk.walk_speed))
        return Journey(legs, int(round(best_dest)), best_dest - depart_sec)

    legs.append(WalkLeg(best_dest_from[0], "dest", dest_walk[best_dest_from[0]]))
    cur = best_dest_from
    while True:
        prev, move, route_name, board_stop, board_time = parent[cur]
        if move == "ride":
            legs.append(RideLeg(route_name, board_stop, board_time, cur[0], int(best[cur])))
            cur = prev
        else:  # walk
            if prev is None:
                legs.append(WalkLeg("origin", cur[0], best[cur] - depart_sec))
                break
            legs.append(WalkLeg(prev[0], cur[0], best[cur] - best[prev]))
            cur = prev
    legs.reverse()
    return Journey(legs, int(round(best_dest)), best_dest - depart_sec)
