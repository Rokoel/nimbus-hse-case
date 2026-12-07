# Operating measurements (laptop replay)

Measured 2026-12-07T20:42:53 on Darwin arm64, Python 3.9.6.

| Check | Target (architecture board) | Measured | Result |
|---|---|---|---|
| Import, validate, classify and freeze 52 weeks | 1,450 records/h base peak; 4,350/h at ×3 | 44,573 records in 4.1 s = 38,992,610 records/h | meets |
| Report and quote pages, 12 leads at once | p95 ≤ 2 s | p95 274 ms, median 89 ms over 240 requests | meets |

Not measured here: the Monday 12:00 publication deadline, export lag, and real network or multi-user hosting. Those stay planning assumptions until the pilot runs on live exports.
