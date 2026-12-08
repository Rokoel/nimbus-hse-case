# Acceptance scorecard

Candidate: app **1.1.0**, rules **1.1.0** (code+rules sha256 `0dfc7ee9484cfdb7`), codebook `codebook_v1.1.md` (366689f7f5b1a20e; named `codebook.md` when scored), data pack c1ae5e5c6b57. Generated 2026-12-08T15:40:22 on Darwin arm64, Python 3.9.6.

Classification rows come from the single scoring of the fresh test (run `test_v2__0dfc7ee9484cfdb7__2026-12-07T21-36-24`). Labels are blind Claude stand-in readings (two per item, a third adjudicating), spot-checked by a second model reader (Codex, 56 of 68 identical; results/spotcheck_v2_codex.md), not by a human. Operating rows are laptop replays.

| Gate | Target | Observed | Sample / period | Verdict | Evidence |
|---|---|---|---|---|---|
| Classification: Payment stuck, store reviews | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (9/9), R 75.0% (9/12); R 95% CI 46.8%–91.1% | 400 records, 12 positives; fresh test v2 | **fail** | results.md |
| Classification: Home navigation, store reviews | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (22/22), R 100.0% (22/22); R 95% CI 85.1%–100.0% | 400 records, 22 positives; fresh test v2 | pass | results.md |
| Classification: Missing cashback, store reviews | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (4/4), R 100.0% (4/4); R 95% CI 51.0%–100.0% | 400 records, 4 positives; fresh test v2 | **insufficient evidence** | results.md |
| Classification: Cashback rules, store reviews | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (31/31), R 91.2% (31/34); R 95% CI 77.0%–97.0% | 400 records, 34 positives; fresh test v2 | pass | results.md |
| Classification: Payment stuck, support chats | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (14/14), R 70.0% (14/20); R 95% CI 48.1%–85.5% | 400 records, 20 positives; fresh test v2 | **fail** | results.md |
| Classification: Home navigation, support chats | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (14/14), R 87.5% (14/16); R 95% CI 64.0%–96.5% | 400 records, 16 positives; fresh test v2 | **insufficient evidence** | results.md |
| Classification: Missing cashback, support chats | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (20/20), R 83.3% (20/24); R 95% CI 64.1%–93.3% | 400 records, 24 positives; fresh test v2 | pass | results.md |
| Classification: Cashback rules, support chats | P ≥ 90%, R ≥ 80%, ≥ 20 positives | P 100.0% (5/5), R 45.5% (5/11); R 95% CI 21.3%–72.0% | 400 records, 11 positives; fresh test v2 | **fail** | results.md |
| Report and quote pages, 12 leads at once | p95 ≤ 2 s | p95 287 ms, median 92 ms | 240 requests; Darwin arm64, Python 3.9.6, 2026-12-08 | passed locally | ops_measurements.md |
| Processing throughput | 1,450 records/h; 4,350/h at ×3 | 33,083,687 records/h (batch replay) | 44,573 records, 52 weeks | passed locally (batch only) | ops_measurements.md |
| Every published count opens its exact evidence | all counts = linked quotes | 52 of 52 weekly editions pass the check | fresh build, weeks 2025-09-01 to 2026-08-24 | pass | Data & evaluation page |
| … and across rebuilds | editions, quotes and decision links unchanged | 2 of 2 tests pass (rebuild twice; interrupted rebuild) | test database | pass | tests/test_integrity.py |
| Withhold incomplete weeks, show last verified edition | declared coverage through week end | 5 of 5 tests pass (partial first week, high-volume partial weeks, complete low-volume week, late-feed replay, no-edition hold); fresh build holds 0 of 52 complete weeks | test database + fresh build | pass | tests/test_integrity.py |
| Sample composition adds up after corrections | topic + residual = denominator | 1 of 1 tests pass (add, remove, reversal) | test database | pass | tests/test_integrity.py |
| Edition links open the exact edition | count and quote IDs of that edition | 1 of 1 tests pass (edition 1 vs revised edition) | test database | pass | tests/test_integrity.py |
| Partial evidence, charts, build fingerprint | no hidden second topic; 0/1-of-1/100% charts; every input fingerprinted | 3 of 3 tests pass (unit tests) | - | pass | tests/test_integrity.py |
| Evaluation provenance | a development run leaves frozen results byte-identical | 2 of 2 tests pass (changed rules, pilot rerun, locked-set refusal) | copy of runs/ | pass | tests/test_evaluation.py |
| Analyst audit queue | ≤ 120 records and ≤ 3 h a week | 52–96 records a week (0–20 with partial evidence); ≈ 78–144 min at an assumed 1.5 min/record | 52 weeks, fresh build | count: pass · time: **unverified** | Audit queue page |
| Freshness and schedule | data ≤ 24 h old; digest ≤ 4 h after both feeds; Monday 12:00 Moscow | start-up replay has no arrival or publication times; needs per-source arrival, cutoff, completion and publication timestamps from live exports | - | **unverified** | - |
| Adoption and handover | 4 consecutive digests; 10 of 12 teams; backup operator unaided | historical snapshots and demo decisions measure neither; needs a live pilot log | - | **unverified** | - |
| Retention and recovery | 12 months of quote evidence; restore evidence and decisions from backup | no backup or retention job is built; the pack has no customer identities | - | **unverified** | - |
| Analyst minutes | ≤ 3 h a week | review and adjudication time was not measured | - | **unverified** | - |

**Release decision rule (audit): not met.** 3 of 8 classification cells pass. The integrity and operating rows that a replay can check pass; the live operating criteria remain open.
