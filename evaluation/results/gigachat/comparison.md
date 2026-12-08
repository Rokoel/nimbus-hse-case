# GigaChat on development data

Generated 2026-12-08T16:45:00 by `evaluation/gigachat_trial.py report` from `nimbus/models/gigachat_cache.jsonl`. Records: the frozen development base (`dev_base_v1.2.json`, 1927 non-empty representative records, enriched set separately). A record without a valid answer counts as a miss for each of its topics. Design: the module docstring.

Earlier runs with a superseded prompt, schema, repair turn or codebook (kept in the cache, not scored here; counts are answers, one per distinct text):

* examples · GigaChat-2-Max · schema b0e790fd · repair turn none · prompts 20fb210d, 6e7f6e8c, 7d92b03d, 8948921f, 9d06c9be: 59 answers, 54 valid, 5 without a valid answer (8.5%)
* minimal · GigaChat-2 · schema bc8b392d · repair turn none · prompts 956d97d8: 59 answers, 42 valid, 17 without a valid answer (28.8%)
* minimal · GigaChat-2-Max · schema b0e790fd · repair turn none · prompts e16366f4: 59 answers, 54 valid, 5 without a valid answer (8.5%)
* minimal · GigaChat-2-Max · schema bc8b392d · repair turn none · prompts 956d97d8: 59 answers, 55 valid, 4 without a valid answer (6.8%)
* minimal · GigaChat-3-Lightning · schema bc8b392d · repair turn none · prompts 956d97d8: 59 answers, 47 valid, 12 without a valid answer (20.3%)

## examples · GigaChat-2-Max · {"max_tokens": 512, "temperature": 0.1}

Answered 1940 development records (1927 of 1927 representative). Valid 1930, invalid 10, API error 0 (failed answers 0.5%). Retried 97. Tokens: 188,014 total, 97 per record (prompt 119,115, completion 68,899, cached 3,617,736). Time 2419 s, 1.2 s per record.

**1 of 8 cells pass** on the answered representative records.

| Cell | Positives | TP | FP | FN (no answer) | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| review/payment_stuck | 28 | 27 | 35 | 1 (1) | 44% (32%–56%) | 96% (82%–99%) | fail |
| review/home_navigation | 60 | 57 | 15 | 3 (0) | 79% (68%–87%) | 95% (86%–98%) | fail |
| review/cashback_missing | 14 | 14 | 11 | 0 (0) | 56% (37%–73%) | 100% (78%–100%) | fail |
| review/cashback_rules | 61 | 57 | 2 | 4 (0) | 97% (88%–99%) | 93% (84%–97%) | pass |
| chat/payment_stuck | 56 | 54 | 74 | 2 (2) | 42% (34%–51%) | 96% (88%–99%) | fail |
| chat/home_navigation | 28 | 28 | 7 | 0 (0) | 80% (64%–90%) | 100% (88%–100%) | fail |
| chat/cashback_missing | 42 | 42 | 5 | 0 (0) | 89% (77%–95%) | 100% (92%–100%) | fail |
| chat/cashback_rules | 21 | 21 | 4 | 0 (0) | 84% (65%–94%) | 100% (85%–100%) | fail |

Enriched diagnostic set (keyword strata; not a precision or recall estimate): review/payment_stuck R - (0), FP 0 · review/home_navigation R - (0), FP 0 · review/cashback_missing R 100% (1), FP 0 · review/cashback_rules R - (0), FP 0 · chat/payment_stuck R - (0), FP 0 · chat/home_navigation R - (0), FP 0 · chat/cashback_missing R - (0), FP 0 · chat/cashback_rules R - (0), FP 0

Paired errors on the same representative records (only one of the two right):

| Cell | only rules v1.1 right | only GigaChat right | only TF-IDF word+char (out-of-fold) right | only GigaChat right |
|---|---|---|---|---|
| review/payment_stuck | 35 | 5 | 34 | 4 |
| review/home_navigation | 15 | 0 | 16 | 12 |
| review/cashback_missing | 11 | 0 | 11 | 4 |
| review/cashback_rules | 6 | 3 | 3 | 8 |
| chat/payment_stuck | 75 | 12 | 75 | 8 |
| chat/home_navigation | 7 | 0 | 7 | 2 |
| chat/cashback_missing | 5 | 3 | 5 | 4 |
| chat/cashback_rules | 4 | 6 | 3 | 3 |

## minimal · GigaChat-2-Max · {"max_tokens": 512, "temperature": 0.1}

Answered 1957 development records (1927 of 1927 representative). Valid 1951, invalid 6, API error 0 (failed answers 0.3%). Retried 116. Tokens: 162,649 total, 83 per record (prompt 97,496, completion 65,153, cached 2,675,186). Time 2537 s, 1.3 s per record.

**1 of 8 cells pass** on the answered representative records.

| Cell | Positives | TP | FP | FN (no answer) | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| review/payment_stuck | 28 | 27 | 32 | 1 (0) | 46% (34%–58%) | 96% (82%–99%) | fail |
| review/home_navigation | 60 | 57 | 9 | 3 (0) | 86% (76%–93%) | 95% (86%–98%) | fail |
| review/cashback_missing | 14 | 14 | 3 | 0 (0) | 82% (59%–94%) | 100% (78%–100%) | fail |
| review/cashback_rules | 61 | 56 | 3 | 5 (1) | 95% (86%–98%) | 92% (82%–96%) | pass |
| chat/payment_stuck | 56 | 54 | 87 | 2 (2) | 38% (31%–47%) | 96% (88%–99%) | fail |
| chat/home_navigation | 28 | 27 | 10 | 1 (1) | 73% (57%–85%) | 96% (82%–99%) | fail |
| chat/cashback_missing | 42 | 42 | 9 | 0 (0) | 82% (70%–90%) | 100% (92%–100%) | fail |
| chat/cashback_rules | 21 | 21 | 5 | 0 (0) | 81% (62%–91%) | 100% (85%–100%) | fail |

Enriched diagnostic set (keyword strata; not a precision or recall estimate): review/payment_stuck R 100% (1), FP 0 · review/home_navigation R - (0), FP 0 · review/cashback_missing R 100% (2), FP 0 · review/cashback_rules R - (0), FP 0 · chat/payment_stuck R 100% (3), FP 2 · chat/home_navigation R - (0), FP 0 · chat/cashback_missing R 89% (9), FP 0 · chat/cashback_rules R - (0), FP 1

Paired errors on the same representative records (only one of the two right):

| Cell | only rules v1.1 right | only GigaChat right | only TF-IDF word+char (out-of-fold) right | only GigaChat right |
|---|---|---|---|---|
| review/payment_stuck | 32 | 5 | 31 | 4 |
| review/home_navigation | 9 | 0 | 10 | 12 |
| review/cashback_missing | 3 | 0 | 3 | 4 |
| review/cashback_rules | 8 | 3 | 5 | 8 |
| chat/payment_stuck | 88 | 12 | 88 | 8 |
| chat/home_navigation | 11 | 0 | 11 | 2 |
| chat/cashback_missing | 8 | 2 | 9 | 4 |
| chat/cashback_rules | 5 | 6 | 4 | 3 |

## Choice

Rule (declared before the runs): more passing cells; on a tie fewer failed answers, then fewer tokens. minimal · GigaChat-2-Max: 1 of 8 cells, failed answers 0.3%, 162,649 tokens; examples · GigaChat-2-Max: 1 of 8 cells, failed answers 0.5%, 188,014 tokens. Chosen: **minimal · GigaChat-2-Max**.
Frozen in `nimbus/models/gigachat.json`: minimal · GigaChat-2-Max, prompt `6496135a`; candidate, not released: 1 of 8 development cells pass.

**Development check: not passed.** Under the decision rule the reserved sample stays unscored, and the released app keeps rules v1.1.
