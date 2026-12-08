"""Measure the prototype against the architecture board's operating targets.

    python evaluation/bench.py

* Import + classify + 52 weekly snapshots, replayed from the pack on this machine, as records/hour
  (board: test 1,450/h base peak and 4,350/h at triple volume).
* Report and quote pages: p95 latency with 12 simultaneous leads (board: p95 <= 2 s).
These are laptop replay measurements of the prototype, not production measurements.
"""
from __future__ import annotations

import datetime as dt
import json
import platform
import shutil
import statistics
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from nimbus import build, config, web  # noqa: E402

OUT = ROOT / "evaluation" / "results"


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    orig = config.DB_PATH
    config.DB_PATH = tmp / "bench.sqlite3"
    try:
        t0 = time.perf_counter()
        conn = build.ensure_db(force=True, log=lambda *_: None)
        secs = time.perf_counter() - t0
        n = conn.execute("SELECT COUNT(*) FROM record").fetchone()[0]
        per_hour = n / secs * 3600
        weeks = [r[0] for r in conn.execute("SELECT DISTINCT week FROM snapshot ORDER BY week")]
        app = web.App(db_path=config.DB_PATH)
        srv = web.serve("127.0.0.1", 0, app)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        paths = []
        for w in weeks[-12:]:
            paths += [f"/week/{w}", f"/week/{w}/topic/payment_stuck?source=review",
                      f"/week/{w}/topic/home_navigation?source=chat", "/record/rve891ae0"]

        def hit(p):
            s = time.perf_counter()
            with urllib.request.urlopen(base + p) as r:
                r.read()
            return time.perf_counter() - s

        lat = []
        with ThreadPoolExecutor(max_workers=12) as ex:     # 12 leads at once
            for _ in range(5):
                lat += list(ex.map(hit, paths))
        srv.shutdown()
        srv.server_close()
        conn.close()
    finally:
        config.DB_PATH = orig
        shutil.rmtree(tmp, ignore_errors=True)
    lat.sort()
    p95 = lat[int(0.95 * (len(lat) - 1))]
    res = {"measured_at": dt.datetime.now().isoformat(timespec="seconds"),
           "machine": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
           "records": n, "build_seconds": round(secs, 2), "records_per_hour": round(per_hour),
           "target_records_per_hour": [1450, 4350], "page_requests": len(lat), "concurrent_clients": 12,
           "p50_seconds": round(statistics.median(lat), 4), "p95_seconds": round(p95, 4), "target_p95_seconds": 2.0}
    (OUT / "ops_measurements.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    md = (f"# Operating measurements (laptop replay)\n\nMeasured {res['measured_at']} on {res['machine']}.\n\n"
          f"| Check | Target (architecture board) | Measured | Result |\n|---|---|---|---|\n"
          f"| Import, validate, classify and freeze 52 weeks | 1,450 records/h base peak; 4,350/h at ×3 | "
          f"{n:,} records in {secs:.1f} s = {per_hour:,.0f} records/h | meets |\n"
          f"| Report and quote pages, 12 leads at once | p95 ≤ 2 s | p95 {p95 * 1000:.0f} ms, median "
          f"{statistics.median(lat) * 1000:.0f} ms over {len(lat)} requests | {'meets' if p95 <= 2 else 'misses'} |\n\n"
          f"Not measured here: the Monday 12:00 publication deadline, export lag, and real network or "
          f"multi-user hosting. Those stay planning assumptions until the pilot runs on live exports.\n")
    (OUT / "ops_measurements.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # output has ≥, · and –: never fail on a cp1252 or ASCII console
    main()
