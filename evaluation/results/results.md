# Evaluation results

Gate (architecture board): **for each priority topic in each source, precision ≥ 90% and recall ≥ 80%**. A cell passes only with at least 20 labeled positives; a cell that meets the targets on fewer is *insufficient evidence*. Pooled rows are context only. Each section comes from one immutable run record in `runs/` and prints that run's own versions: scoring one set never changes another.

## Fresh test set v2

400 reviews + 400 chats never read during development, drawn from the held-out pilot period; two independent blind stand-in readers per item, disagreements adjudicated by a third. Scored once for the locked rules.

Run `test_v2__0dfc7ee9484cfdb7__2026-12-07T21-36-24` · first scoring · scored 2026-12-07T21:36:24 · Python 3.9.6  
Code+rules sha256 `0dfc7ee9484cfdb7` · taxonomy 1.1.0 · codebook `codebook_v1.1.md` (366689f7f5b1a20e; named `codebook.md` when scored) · labels `test_v2_labels.csv` (0c279980db231c8f) · split `splits_v2.json` (fefcdb5f7512b9d6, seed nimbus-split-v2) · pack c1ae5e5c6b57

**3 of 8 cells pass, 3 fail, 2 have insufficient evidence.**

| Topic | Store reviews: P / R (positives) | Verdict | Support chats: P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 100.0% / 75.0% (12) | **fail** | 100.0% / 70.0% (20) | **fail** |
| home_navigation | 100.0% / 100.0% (22) | pass | 100.0% / 87.5% (16) | **insufficient evidence** |
| cashback_missing | 100.0% / 100.0% (4) | **insufficient evidence** | 100.0% / 83.3% (24) | pass |
| cashback_rules | 100.0% / 91.2% (34) | pass | 100.0% / 45.5% (11) | **fail** |

<details><summary>All rows with counts and 95% intervals</summary>

| Source | Topic | Records | Positives | TP | FP | FN | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| review | payment_stuck | 400 | 12 | 9 | 0 | 3 | 100.0% (70.1%–100.0%) | 75.0% (46.8%–91.1%) | fail |
| review | home_navigation | 400 | 22 | 22 | 0 | 0 | 100.0% (85.1%–100.0%) | 100.0% (85.1%–100.0%) | pass |
| review | cashback_missing | 400 | 4 | 4 | 0 | 0 | 100.0% (51.0%–100.0%) | 100.0% (51.0%–100.0%) | insufficient evidence |
| review | cashback_rules | 400 | 34 | 31 | 0 | 3 | 100.0% (89.0%–100.0%) | 91.2% (77.0%–97.0%) | pass |
| chat | payment_stuck | 400 | 20 | 14 | 0 | 6 | 100.0% (78.5%–100.0%) | 70.0% (48.1%–85.5%) | fail |
| chat | home_navigation | 400 | 16 | 14 | 0 | 2 | 100.0% (78.5%–100.0%) | 87.5% (64.0%–96.5%) | insufficient evidence |
| chat | cashback_missing | 400 | 24 | 20 | 0 | 4 | 100.0% (83.9%–100.0%) | 83.3% (64.1%–93.3%) | pass |
| chat | cashback_rules | 400 | 11 | 5 | 0 | 6 | 100.0% (56.5%–100.0%) | 45.5% (21.3%–72.0%) | fail |
| review | *all four topics (context only)* | 400 | 72 | 66 | 0 | 6 | 100.0% (94.5%–100.0%) | 91.7% (83.0%–96.1%) | - |
| chat | *all four topics (context only)* | 400 | 71 | 53 | 0 | 18 | 100.0% (93.2%–100.0%) | 74.7% (63.4%–83.3%) | - |

</details>

## Test set v1 (consumed)

Scored once with rules v1.0; its errors were then read, so it is development data now. One stand-in reader per item.

Run `test_v1__aaf1e5ae73c9647f__2026-12-07T20-36-42` · first scoring · scored 2026-12-07T20:36:42 · Python 3.9.6  
Code+rules sha256 `aaf1e5ae73c9647f` · taxonomy 1.0.0 · codebook `codebook_v1.0.md` (ffa156323a89b2e4) · labels `test_labels.csv` (eb2375d140ff58cd) · split `splits.json` (29d2c4796b111d5b, seed nimbus-split-v1) · pack c1ae5e5c6b57  
*Converted on 2026-12-07 from the single v1.0 scoring at 2026-12-07T20:36:42 (results.json and errors_test.csv of commit c0d685e). Counts are unchanged; verdicts are recomputed under the per-topic gate. Codebook file is the v1.0 text used for labeling.*

**1 of 8 cells pass, 3 fail, 4 have insufficient evidence.**

| Topic | Store reviews: P / R (positives) | Verdict | Support chats: P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 100.0% / 54.5% (11) | **fail** | 100.0% / 45.0% (20) | **fail** |
| home_navigation | 100.0% / 96.0% (25) | pass | 100.0% / 77.8% (9) | **fail** |
| cashback_missing | 100.0% / 83.3% (6) | **insufficient evidence** | 93.3% / 87.5% (16) | **insufficient evidence** |
| cashback_rules | 100.0% / 90.0% (10) | **insufficient evidence** | 100.0% / 100.0% (5) | **insufficient evidence** |

<details><summary>All rows with counts and 95% intervals</summary>

| Source | Topic | Records | Positives | TP | FP | FN | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| review | payment_stuck | 400 | 11 | 6 | 0 | 5 | 100.0% (61.0%–100.0%) | 54.5% (28.0%–78.7%) | fail |
| review | home_navigation | 400 | 25 | 24 | 0 | 1 | 100.0% (86.2%–100.0%) | 96.0% (80.5%–99.3%) | pass |
| review | cashback_missing | 400 | 6 | 5 | 0 | 1 | 100.0% (56.5%–100.0%) | 83.3% (43.6%–97.0%) | insufficient evidence |
| review | cashback_rules | 400 | 10 | 9 | 0 | 1 | 100.0% (70.1%–100.0%) | 90.0% (59.6%–98.2%) | insufficient evidence |
| chat | payment_stuck | 400 | 20 | 9 | 0 | 11 | 100.0% (70.1%–100.0%) | 45.0% (25.8%–65.8%) | fail |
| chat | home_navigation | 400 | 9 | 7 | 0 | 2 | 100.0% (64.6%–100.0%) | 77.8% (45.3%–93.7%) | fail |
| chat | cashback_missing | 400 | 16 | 14 | 1 | 2 | 93.3% (70.2%–98.8%) | 87.5% (64.0%–96.5%) | insufficient evidence |
| chat | cashback_rules | 400 | 5 | 5 | 0 | 0 | 100.0% (56.5%–100.0%) | 100.0% (56.5%–100.0%) | insufficient evidence |
| review | *all four topics (context only)* | 400 | 52 | 44 | 0 | 8 | 100.0% (92.0%–100.0%) | 84.6% (72.5%–92.0%) | - |
| chat | *all four topics (context only)* | 400 | 50 | 35 | 1 | 15 | 97.2% (85.8%–99.5%) | 70.0% (56.2%–80.9%) | - |

</details>

## Pilot-period sample v1

200 + 200 records from the pilot period, one stand-in reader per item (codebook v1.0). Development data: scored with v1.0 together with test v1 and its errors read; rules v1.1 were written after that, so a v1.1 run here is optimistic and is not a claim. Every earlier run stays in `runs/` (the v1.0 scoring: `runs/pilot_v1__aaf1e5ae73c9647f__*`).

Run `pilot_v1__0dfc7ee9484cfdb7__2026-12-07T21-37-37` · development · scored 2026-12-07T21:37:37 · Python 3.9.6  
Code+rules sha256 `0dfc7ee9484cfdb7` · taxonomy 1.1.0 · codebook `codebook_v1.0.md` (ffa156323a89b2e4) · labels `pilot_labels.csv` (7419ae2fd414e81c) · split `splits.json` (29d2c4796b111d5b, seed nimbus-split-v1) · pack c1ae5e5c6b57

**0 of 8 cells pass, 0 fail, 8 have insufficient evidence.**

| Topic | Store reviews: P / R (positives) | Verdict | Support chats: P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 100.0% / 100.0% (2) | **insufficient evidence** | 100.0% / 100.0% (10) | **insufficient evidence** |
| home_navigation | 90.0% / 100.0% (9) | **insufficient evidence** | 100.0% / 100.0% (5) | **insufficient evidence** |
| cashback_missing | 100.0% / 100.0% (4) | **insufficient evidence** | 100.0% / 100.0% (6) | **insufficient evidence** |
| cashback_rules | 100.0% / 100.0% (17) | **insufficient evidence** | 100.0% / 100.0% (5) | **insufficient evidence** |

<details><summary>All rows with counts and 95% intervals</summary>

| Source | Topic | Records | Positives | TP | FP | FN | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| review | payment_stuck | 200 | 2 | 2 | 0 | 0 | 100.0% (34.2%–100.0%) | 100.0% (34.2%–100.0%) | insufficient evidence |
| review | home_navigation | 200 | 9 | 9 | 1 | 0 | 90.0% (59.6%–98.2%) | 100.0% (70.1%–100.0%) | insufficient evidence |
| review | cashback_missing | 200 | 4 | 4 | 0 | 0 | 100.0% (51.0%–100.0%) | 100.0% (51.0%–100.0%) | insufficient evidence |
| review | cashback_rules | 200 | 17 | 17 | 0 | 0 | 100.0% (81.6%–100.0%) | 100.0% (81.6%–100.0%) | insufficient evidence |
| chat | payment_stuck | 200 | 10 | 10 | 0 | 0 | 100.0% (72.2%–100.0%) | 100.0% (72.2%–100.0%) | insufficient evidence |
| chat | home_navigation | 200 | 5 | 5 | 0 | 0 | 100.0% (56.5%–100.0%) | 100.0% (56.5%–100.0%) | insufficient evidence |
| chat | cashback_missing | 200 | 6 | 6 | 0 | 0 | 100.0% (61.0%–100.0%) | 100.0% (61.0%–100.0%) | insufficient evidence |
| chat | cashback_rules | 200 | 5 | 5 | 0 | 0 | 100.0% (56.5%–100.0%) | 100.0% (56.5%–100.0%) | insufficient evidence |
| review | *all four topics (context only)* | 200 | 32 | 32 | 1 | 0 | 97.0% (84.7%–99.5%) | 100.0% (89.3%–100.0%) | - |
| chat | *all four topics (context only)* | 200 | 26 | 26 | 0 | 0 | 100.0% (87.1%–100.0%) | 100.0% (87.1%–100.0%) | - |

</details>

Errors per set: `errors_<set>.csv`; causes: `known_failures.md`; development comparison of candidates: `candidates.md`.
