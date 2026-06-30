from coarse import build_graph, lower_bounds, crowflies_bounds
from router import _search


class Planner:
    """Holds the feed, walk index, and (for the graph heuristic) the static
    heuristic graph in RAM, so per-query work excludes all static setup.
    This is the in-RAM handle a server would reuse across queries."""

    def __init__(self, feed, walk, max_walk_s, vmax=30.0, heuristic="graph"):
        if heuristic not in ("graph", "crowflies"):
            raise ValueError("heuristic must be 'graph' or 'crowflies'")
        self.feed = feed
        self.walk = walk
        self.max_walk_s = max_walk_s
        self.vmax = vmax
        self.heuristic = heuristic
        self.walk_adj = walk.adjacency(max_walk_s)  # precomputed stop-to-stop walk connectivity
        self.graph = build_graph(feed, walk, max_walk_s) if heuristic == "graph" else None

    def bounds(self, dest):
        """Per-query lower-bound table (split out so a benchmark can time it)."""
        if self.heuristic == "graph":
            return lower_bounds(self.graph, self.feed, self.walk, dest,
                                self.max_walk_s, self.vmax)
        return crowflies_bounds(self.feed, dest, self.vmax)

    def plan(self, origin, dest, depart_sec, min_transfer_s=90):
        h = self.bounds(dest)
        return _search(self.feed, self.walk, self.walk_adj, origin, dest, depart_sec, h,
                       self.max_walk_s, min_transfer_s)
