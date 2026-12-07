# TF-IDF candidates on development data

Generated 2026-12-07T23:32:59 by `evaluation/train_tfidf.py compare` (Python 3.12.5, scikit-learn 1.8.0). Labels `dev_v1.2_labels.csv` (11029841ccc39d5f), codebook v1.2 (d11b75ffebbe3bc3). Design: see the module docstring; everything below is out-of-fold.

**Representative development records:** 1000 reviews and 1000 chats (test v1, pilot v1, test v2; labels reconciled to codebook v1.2). These were read while writing rules v1.1, so the rules' row is optimistic; the TF-IDF rows are honest out-of-fold estimates on the same records.

## rules v1.1

4 of 8 cells pass, 3 fail, 1 insufficient evidence. Unresolved (topic, record) pairs: reviews 19, chats 22.

| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 100% / 79% (28) | **fail** | 100% / 77% (56) | **fail** |
| home_navigation | 100% / 95% (60) | pass | 100% / 100% (28) | pass |
| cashback_missing | 100% / 100% (14) | **insufficient evidence** | 95% / 98% (42) | pass |
| cashback_rules | 100% / 95% (61) | pass | 100% / 71% (21) | **fail** |

## TF-IDF baseline (earlier, stdlib)

3 of 8 cells pass, 5 fail, 0 insufficient evidence. Unresolved (topic, record) pairs: reviews 42, chats 43.

| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 88% / 79% (28) | **fail** | 96% / 79% (56) | **fail** |
| home_navigation | 89% / 78% (60) | **fail** | 85% / 82% (28) | **fail** |
| cashback_missing | 86% / 86% (14) | **fail** | 98% / 98% (42) | pass |
| cashback_rules | 98% / 87% (61) | pass | 90% / 86% (21) | pass |

## TF-IDF word

6 of 8 cells pass, 2 fail, 0 insufficient evidence. Unresolved (topic, record) pairs: reviews 75, chats 51.

| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 92% / 86% (28) | pass | 94% / 86% (56) | pass |
| home_navigation | 93% / 85% (60) | pass | 90% / 96% (28) | pass |
| cashback_missing | 86% / 86% (14) | **fail** | 100% / 95% (42) | pass |
| cashback_rules | 96% / 85% (61) | pass | 86% / 86% (21) | **fail** |

## TF-IDF char

5 of 8 cells pass, 3 fail, 0 insufficient evidence. Unresolved (topic, record) pairs: reviews 47, chats 29.

| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 90% / 93% (28) | **fail** | 96% / 89% (56) | pass |
| home_navigation | 92% / 80% (60) | pass | 93% / 96% (28) | pass |
| cashback_missing | 92% / 79% (14) | **fail** | 95% / 93% (42) | pass |
| cashback_rules | 94% / 80% (61) | pass | 78% / 86% (21) | **fail** |

## TF-IDF word+char

6 of 8 cells pass, 2 fail, 0 insufficient evidence. Unresolved (topic, record) pairs: reviews 26, chats 24.

| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 89% / 89% (28) | **fail** | 98% / 86% (56) | pass |
| home_navigation | 91% / 85% (60) | pass | 93% / 100% (28) | pass |
| cashback_missing | 86% / 86% (14) | **fail** | 95% / 95% (42) | pass |
| cashback_rules | 96% / 85% (61) | pass | 95% / 86% (21) | pass |

## TF-IDF word+char+numtok

6 of 8 cells pass, 2 fail, 0 insufficient evidence. Unresolved (topic, record) pairs: reviews 34, chats 32.

| Topic | Reviews P / R (positives) | Verdict | Chats P / R (positives) | Verdict |
|---|---|---|---|---|
| payment_stuck | 89% / 89% (28) | **fail** | 98% / 86% (56) | pass |
| home_navigation | 91% / 85% (60) | pass | 93% / 100% (28) | pass |
| cashback_missing | 86% / 86% (14) | **fail** | 95% / 98% (42) | pass |
| cashback_rules | 96% / 85% (61) | pass | 90% / 86% (21) | pass |

## Detail: counts and intervals

| Candidate | Cell | Positives (groups) | TP | FP | FN (of them unresolved) | Precision (95% CI) | Recall (95% CI) |
|---|---|---|---|---|---|---|---|
| rules v1.1 | review/payment_stuck | 28 (28) | 22 | 0 | 6 (1) | 100% (85%–100%) | 79% (60%–90%) |
| rules v1.1 | review/home_navigation | 60 (48) | 57 | 0 | 3 (0) | 100% (94%–100%) | 95% (86%–98%) |
| rules v1.1 | review/cashback_missing | 14 (12) | 14 | 0 | 0 (0) | 100% (78%–100%) | 100% (78%–100%) |
| rules v1.1 | review/cashback_rules | 61 (53) | 58 | 0 | 3 (0) | 100% (94%–100%) | 95% (87%–98%) |
| rules v1.1 | chat/payment_stuck | 56 (45) | 43 | 0 | 13 (0) | 100% (92%–100%) | 77% (64%–86%) |
| rules v1.1 | chat/home_navigation | 28 (17) | 28 | 0 | 0 (0) | 100% (88%–100%) | 100% (88%–100%) |
| rules v1.1 | chat/cashback_missing | 42 (34) | 41 | 2 | 1 (0) | 95% (85%–99%) | 98% (88%–100%) |
| rules v1.1 | chat/cashback_rules | 21 (17) | 15 | 0 | 6 (1) | 100% (80%–100%) | 71% (50%–86%) |
| TF-IDF baseline (earlier, stdlib) | review/payment_stuck | 28 (28) | 22 | 3 | 6 (6) | 88% (70%–96%) | 79% (60%–90%) |
| TF-IDF baseline (earlier, stdlib) | review/home_navigation | 60 (48) | 47 | 6 | 13 (7) | 89% (77%–95%) | 78% (66%–87%) |
| TF-IDF baseline (earlier, stdlib) | review/cashback_missing | 14 (12) | 12 | 2 | 2 (1) | 86% (60%–96%) | 86% (60%–96%) |
| TF-IDF baseline (earlier, stdlib) | review/cashback_rules | 61 (53) | 53 | 1 | 8 (3) | 98% (90%–100%) | 87% (76%–93%) |
| TF-IDF baseline (earlier, stdlib) | chat/payment_stuck | 56 (45) | 44 | 2 | 12 (7) | 96% (85%–99%) | 79% (66%–87%) |
| TF-IDF baseline (earlier, stdlib) | chat/home_navigation | 28 (17) | 23 | 4 | 5 (4) | 85% (68%–94%) | 82% (64%–92%) |
| TF-IDF baseline (earlier, stdlib) | chat/cashback_missing | 42 (34) | 41 | 1 | 1 (0) | 98% (88%–100%) | 98% (88%–100%) |
| TF-IDF baseline (earlier, stdlib) | chat/cashback_rules | 21 (17) | 18 | 2 | 3 (2) | 90% (70%–97%) | 86% (65%–95%) |
| TF-IDF word | review/payment_stuck | 28 (28) | 24 | 2 | 4 (3) | 92% (76%–98%) | 86% (69%–94%) |
| TF-IDF word | review/home_navigation | 60 (48) | 51 | 4 | 9 (5) | 93% (83%–97%) | 85% (74%–92%) |
| TF-IDF word | review/cashback_missing | 14 (12) | 12 | 2 | 2 (1) | 86% (60%–96%) | 86% (60%–96%) |
| TF-IDF word | review/cashback_rules | 61 (53) | 52 | 2 | 9 (6) | 96% (87%–99%) | 85% (74%–92%) |
| TF-IDF word | chat/payment_stuck | 56 (45) | 48 | 3 | 8 (2) | 94% (84%–98%) | 86% (74%–93%) |
| TF-IDF word | chat/home_navigation | 28 (17) | 27 | 3 | 1 (1) | 90% (74%–97%) | 96% (82%–99%) |
| TF-IDF word | chat/cashback_missing | 42 (34) | 40 | 0 | 2 (1) | 100% (91%–100%) | 95% (84%–99%) |
| TF-IDF word | chat/cashback_rules | 21 (17) | 18 | 3 | 3 (3) | 86% (65%–95%) | 86% (65%–95%) |
| TF-IDF char | review/payment_stuck | 28 (28) | 26 | 3 | 2 (2) | 90% (74%–96%) | 93% (77%–98%) |
| TF-IDF char | review/home_navigation | 60 (48) | 48 | 4 | 12 (10) | 92% (82%–97%) | 80% (68%–88%) |
| TF-IDF char | review/cashback_missing | 14 (12) | 11 | 1 | 3 (2) | 92% (65%–99%) | 79% (52%–92%) |
| TF-IDF char | review/cashback_rules | 61 (53) | 49 | 3 | 12 (8) | 94% (84%–98%) | 80% (69%–88%) |
| TF-IDF char | chat/payment_stuck | 56 (45) | 50 | 2 | 6 (4) | 96% (87%–99%) | 89% (79%–95%) |
| TF-IDF char | chat/home_navigation | 28 (17) | 27 | 2 | 1 (1) | 93% (78%–98%) | 96% (82%–99%) |
| TF-IDF char | chat/cashback_missing | 42 (34) | 39 | 2 | 3 (1) | 95% (84%–99%) | 93% (81%–98%) |
| TF-IDF char | chat/cashback_rules | 21 (17) | 18 | 5 | 3 (1) | 78% (58%–90%) | 86% (65%–95%) |
| TF-IDF word+char | review/payment_stuck | 28 (28) | 25 | 3 | 3 (2) | 89% (73%–96%) | 89% (73%–96%) |
| TF-IDF word+char | review/home_navigation | 60 (48) | 51 | 5 | 9 (5) | 91% (81%–96%) | 85% (74%–92%) |
| TF-IDF word+char | review/cashback_missing | 14 (12) | 12 | 2 | 2 (1) | 86% (60%–96%) | 86% (60%–96%) |
| TF-IDF word+char | review/cashback_rules | 61 (53) | 52 | 2 | 9 (4) | 96% (87%–99%) | 85% (74%–92%) |
| TF-IDF word+char | chat/payment_stuck | 56 (45) | 48 | 1 | 8 (4) | 98% (89%–100%) | 86% (74%–93%) |
| TF-IDF word+char | chat/home_navigation | 28 (17) | 28 | 2 | 0 (0) | 93% (79%–98%) | 100% (88%–100%) |
| TF-IDF word+char | chat/cashback_missing | 42 (34) | 40 | 2 | 2 (1) | 95% (84%–99%) | 95% (84%–99%) |
| TF-IDF word+char | chat/cashback_rules | 21 (17) | 18 | 1 | 3 (0) | 95% (75%–99%) | 86% (65%–95%) |
| TF-IDF word+char+numtok | review/payment_stuck | 28 (28) | 25 | 3 | 3 (3) | 89% (73%–96%) | 89% (73%–96%) |
| TF-IDF word+char+numtok | review/home_navigation | 60 (48) | 51 | 5 | 9 (7) | 91% (81%–96%) | 85% (74%–92%) |
| TF-IDF word+char+numtok | review/cashback_missing | 14 (12) | 12 | 2 | 2 (1) | 86% (60%–96%) | 86% (60%–96%) |
| TF-IDF word+char+numtok | review/cashback_rules | 61 (53) | 52 | 2 | 9 (5) | 96% (87%–99%) | 85% (74%–92%) |
| TF-IDF word+char+numtok | chat/payment_stuck | 56 (45) | 48 | 1 | 8 (3) | 98% (89%–100%) | 86% (74%–93%) |
| TF-IDF word+char+numtok | chat/home_navigation | 28 (17) | 28 | 2 | 0 (0) | 93% (79%–98%) | 100% (88%–100%) |
| TF-IDF word+char+numtok | chat/cashback_missing | 42 (34) | 41 | 2 | 1 (0) | 95% (85%–99%) | 98% (88%–100%) |
| TF-IDF word+char+numtok | chat/cashback_rules | 21 (17) | 18 | 2 | 3 (1) | 90% (70%–97%) | 86% (65%–95%) |

## Enriched diagnostic set (not representative)

Keyword-selected records, used for training. Recall here is on deliberately enriched positives and FP on deliberately chosen counterexamples; neither estimates production precision or recall.

| Candidate | review payment_stuck | review home_navigation | review cashback_missing | review cashback_rules | chat payment_stuck | chat home_navigation | chat cashback_missing | chat cashback_rules |
|---|---|---|---|---|---|---|---|---|
| rules v1.1 | R 87% (63), FP 0 | R 100% (29), FP 0 | R 100% (81), FP 0 | R 96% (26), FP 0 | R 72% (39), FP 0 | R 100% (11), FP 0 | R 100% (74), FP 9 | R 64% (22), FP 2 |
| TF-IDF baseline (earlier, stdlib) | R 83% (63), FP 0 | R 79% (29), FP 3 | R 91% (81), FP 1 | R 92% (26), FP 0 | R 90% (39), FP 2 | R 91% (11), FP 0 | R 100% (74), FP 2 | R 100% (22), FP 4 |
| TF-IDF word | R 86% (63), FP 2 | R 86% (29), FP 3 | R 95% (81), FP 1 | R 88% (26), FP 0 | R 95% (39), FP 2 | R 100% (11), FP 0 | R 100% (74), FP 1 | R 100% (22), FP 5 |
| TF-IDF char | R 90% (63), FP 0 | R 86% (29), FP 5 | R 93% (81), FP 1 | R 88% (26), FP 1 | R 97% (39), FP 0 | R 100% (11), FP 1 | R 97% (74), FP 3 | R 95% (22), FP 5 |
| TF-IDF word+char | R 90% (63), FP 0 | R 90% (29), FP 3 | R 99% (81), FP 1 | R 88% (26), FP 0 | R 97% (39), FP 1 | R 100% (11), FP 0 | R 100% (74), FP 3 | R 100% (22), FP 4 |
| TF-IDF word+char+numtok | R 89% (63), FP 0 | R 93% (29), FP 3 | R 98% (81), FP 1 | R 96% (26), FP 0 | R 95% (39), FP 0 | R 100% (11), FP 0 | R 100% (74), FP 3 | R 100% (22), FP 4 |

## Positive template groups per outer fold (representative / all)

| Fold | Records | review payment_stuck | review home_navigation | review cashback_missing | review cashback_rules | chat payment_stuck | chat home_navigation | chat cashback_missing | chat cashback_rules |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 539 | 4 / 18 | 12 / 18 | 1 / 18 | 13 / 17 | 9 / 14 | 4 / 5 | 3 / 5 | 0 / 1 |
| 1 | 455 | 8 / 16 | 11 / 14 | 1 / 6 | 8 / 14 | 8 / 12 | 2 / 3 | 10 / 15 | 3 / 4 |
| 2 | 588 | 7 / 18 | 7 / 13 | 1 / 10 | 4 / 6 | 11 / 20 | 3 / 3 | 7 / 20 | 1 / 6 |
| 3 | 553 | 5 / 17 | 6 / 9 | 2 / 13 | 16 / 21 | 7 / 10 | 6 / 6 | 8 / 15 | 5 / 8 |
| 4 | 452 | 4 / 13 | 12 / 20 | 7 / 21 | 12 / 17 | 10 / 17 | 2 / 3 | 6 / 14 | 8 / 9 |

## Paired errors: TF-IDF word+char vs rules v1.1 (representative)

| Cell | Only the rules right | Only TF-IDF right |
|---|---|---|
| review/payment_stuck | 5 | 5 |
| review/home_navigation | 12 | 1 |
| review/cashback_missing | 4 | 0 |
| review/cashback_rules | 11 | 3 |
| chat/payment_stuck | 3 | 7 |
| chat/home_navigation | 2 | 0 |
| chat/cashback_missing | 2 | 1 |
| chat/cashback_rules | 3 | 5 |

Every record is listed with its text in `paired_errors.csv`.
