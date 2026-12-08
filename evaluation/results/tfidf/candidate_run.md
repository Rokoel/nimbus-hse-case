# Candidate run: TF-IDF vs rules v1.1 on all historical weeks

Rules `1.1.0` and model `tfidf-1.1.0`, each built from scratch in its own database (52 weekly editions; held editions: rules 0, model 0). Shares are pooled over the weekly samples. These are differences, not accuracy: accuracy is in `comparison.md`.

| Source | Topic | Rules: all weeks | Model: all weeks | Rules: pilot weeks | Model: pilot weeks | Records only the rules assign | Records only the model assigns |
|---|---|---|---|---|---|---|---|
| Store reviews | payment_stuck | 2.68% (450 of 16,784) | 3.01% (506 of 16,784) | 1.34% (43 of 3,200) | 1.75% (56 of 3,200) | 45 | 213 |
| Store reviews | home_navigation | 5.34% (897 of 16,784) | 5.79% (971 of 16,784) | 5.84% (187 of 3,200) | 6.59% (211 of 3,200) | 33 | 205 |
| Store reviews | cashback_missing | 2.20% (370 of 16,784) | 2.39% (401 of 16,784) | 1.75% (56 of 3,200) | 1.88% (60 of 3,200) | 13 | 73 |
| Store reviews | cashback_rules | 2.80% (470 of 16,784) | 3.06% (514 of 16,784) | 5.72% (183 of 3,200) | 6.19% (198 of 3,200) | 27 | 97 |
| Support chats | payment_stuck | 3.45% (187 of 5,418) | 4.56% (247 of 5,418) | 3.20% (33 of 1,030) | 4.27% (44 of 1,030) | 2 | 63 |
| Support chats | home_navigation | 2.44% (132 of 5,418) | 2.49% (135 of 5,418) | 3.50% (36 of 1,030) | 3.40% (35 of 1,030) | 1 | 4 |
| Support chats | cashback_missing | 5.15% (279 of 5,418) | 5.00% (271 of 5,418) | 4.56% (47 of 1,030) | 4.56% (47 of 1,030) | 13 | 5 |
| Support chats | cashback_rules | 1.07% (58 of 5,418) | 1.38% (75 of 5,418) | 1.84% (19 of 1,030) | 2.91% (30 of 1,030) | 4 | 21 |

| Weekly audit | Rules v1.1 | Model |
|---|---|---|
| Queue (records), min–max | 52–96 | 55–92 |
| Minutes at an assumed 1.5 min/record, min–max | 78–144 | 82–138 |
| Sampled records left unresolved, min–max | 0–20 | 0–15 |

Across the whole ledger (44,573 records) the model and the rules disagree on 819 (record, topic) pairs: 138 only the rules assign and 681 only the model assigns. Audit minutes are an assumed rate, not a measurement.

Rollback: switching `--classifier` back to `rules` re-classifies the live tables and keeps every frozen edition, its quotes and every decision (`tests/test_tfidf.py`, RolloutAndRollback).
