# Results on the frozen test set and the pilot

Metric: precision = TP/(TP+FP), recall = TP/(TP+FN), counted per (record, topic) for the four priority topics. Threshold (spec): precision ≥ 90% and recall ≥ 80% per source. 95% intervals are Wilson.

Versions: app 1.0.0 · code+rules sha256 aaf1e5ae73c9647f · taxonomy 1.0.0 · codebook v1.0 · pack c1ae5e5c6b57 · split seed nimbus-split-v1 · scored 2026-12-07T20:43:07 · Python 3.9.6

Test set: 400 reviews + 400 chats drawn at random from 2026-01-05 to 2026-07-05. Pilot: the held-out 8 weeks 2026-07-06 to 2026-08-30; 6,206 reviews and 1,030 chats in the pack (≈731,560 real records at the export rates), of which 200 + 200 were labeled.

| Set | Source | Topic | Records | Positives | TP | FP | FN | Precision (95% CI) | Recall (95% CI) | Meets ≥90% P / ≥80% R |
|---|---|---|---|---|---|---|---|---|---|---|
| test | review | **all four topics** | 400 | 52 | 44 | 0 | 8 | 100.0% (92.0%–100.0%) | 84.6% (72.5%–92.0%) | yes |
| test | chat | **all four topics** | 400 | 50 | 35 | 1 | 15 | 97.2% (85.8%–99.5%) | 70.0% (56.2%–80.9%) | **no** |
| test | both | **all four topics** | 800 | 102 | 79 | 1 | 23 | 98.8% (93.2%–99.8%) | 77.5% (68.4%–84.5%) | **no** |
| test | review | payment_stuck | 400 | 11 | 6 | 0 | 5 | 100.0% (61.0%–100.0%) | 54.5% (28.0%–78.7%) | **no** (thin) |
| test | review | home_navigation | 400 | 25 | 24 | 0 | 1 | 100.0% (86.2%–100.0%) | 96.0% (80.5%–99.3%) | yes |
| test | review | cashback_missing | 400 | 6 | 5 | 0 | 1 | 100.0% (56.5%–100.0%) | 83.3% (43.6%–97.0%) | yes (thin) |
| test | review | cashback_rules | 400 | 10 | 9 | 0 | 1 | 100.0% (70.1%–100.0%) | 90.0% (59.6%–98.2%) | yes (thin) |
| test | chat | payment_stuck | 400 | 20 | 9 | 0 | 11 | 100.0% (70.1%–100.0%) | 45.0% (25.8%–65.8%) | **no** |
| test | chat | home_navigation | 400 | 9 | 7 | 0 | 2 | 100.0% (64.6%–100.0%) | 77.8% (45.3%–93.7%) | **no** (thin) |
| test | chat | cashback_missing | 400 | 16 | 14 | 1 | 2 | 93.3% (70.2%–98.8%) | 87.5% (64.0%–96.5%) | yes (thin) |
| test | chat | cashback_rules | 400 | 5 | 5 | 0 | 0 | 100.0% (56.5%–100.0%) | 100.0% (56.5%–100.0%) | yes (thin) |
| pilot | review | **all four topics** | 200 | 32 | 30 | 1 | 2 | 96.8% (83.8%–99.4%) | 93.8% (79.8%–98.3%) | yes |
| pilot | chat | **all four topics** | 200 | 26 | 20 | 0 | 6 | 100.0% (83.9%–100.0%) | 76.9% (58.0%–89.0%) | **no** |
| pilot | both | **all four topics** | 400 | 58 | 50 | 1 | 8 | 98.0% (89.7%–99.7%) | 86.2% (75.1%–92.8%) | yes |
| pilot | review | payment_stuck | 200 | 2 | 1 | 0 | 1 | 100.0% (20.6%–100.0%) | 50.0% (9.4%–90.5%) | **no** (thin) |
| pilot | review | home_navigation | 200 | 9 | 8 | 1 | 1 | 88.9% (56.5%–98.0%) | 88.9% (56.5%–98.0%) | **no** (thin) |
| pilot | review | cashback_missing | 200 | 4 | 4 | 0 | 0 | 100.0% (51.0%–100.0%) | 100.0% (51.0%–100.0%) | yes (thin) |
| pilot | review | cashback_rules | 200 | 17 | 17 | 0 | 0 | 100.0% (81.6%–100.0%) | 100.0% (81.6%–100.0%) | yes (thin) |
| pilot | chat | payment_stuck | 200 | 10 | 4 | 0 | 6 | 100.0% (51.0%–100.0%) | 40.0% (16.8%–68.7%) | **no** (thin) |
| pilot | chat | home_navigation | 200 | 5 | 5 | 0 | 0 | 100.0% (56.5%–100.0%) | 100.0% (56.5%–100.0%) | yes (thin) |
| pilot | chat | cashback_missing | 200 | 6 | 6 | 0 | 0 | 100.0% (61.0%–100.0%) | 100.0% (61.0%–100.0%) | yes (thin) |
| pilot | chat | cashback_rules | 200 | 5 | 5 | 0 | 0 | 100.0% (56.5%–100.0%) | 100.0% (56.5%–100.0%) | yes (thin) |

Pooled rows are the headline. Topic rows marked *thin* have fewer than 20 positives: read them as examples, not rates. Errors: `errors_test.csv`, `errors_pilot.csv`; causes: `known_failures.md`.
