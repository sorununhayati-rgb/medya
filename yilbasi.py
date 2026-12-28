"""One-off New Year Reel (30 Dec 2026 19:30 TSI). Reuses instagram.py unchanged; manual runs are read-only."""
import datetime as dt
import os
import tempfile

import instagram as ig

AT = dt.datetime(2026, 12, 30, 19, 30, tzinfo=ig.TZ)
ig.NUMBERS = ("Yilbasi",)
ig.slot = lambda now: ("Yilbasi", AT) if -2100 <= (now - AT).total_seconds() <= 7200 else None
_graph = ig.graph


def graph(path, post=False, **params):
    if params.get("media_type") == "REELS":
        params["thumb_offset"] = "1000"
    return _graph(path, post, **params)


ig.graph = graph

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        os.chdir(temp)
        ig.main()
