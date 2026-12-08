# GigaChat on development data

Generated 2026-12-08T14:58:47 by `evaluation/gigachat_trial.py report` from `nimbus/models/gigachat_cache.jsonl`. Records: the frozen development base (`dev_base_v1.2.json`, 1927 non-empty representative records, enriched set separately). A record without a valid answer counts as a miss for each of its topics. Design: the module docstring.

## minimal · GigaChat-2 · {"max_tokens": 512, "temperature": 0.1}

Answered 75 development records (75 of 1927 representative; partial, so no verdict). Valid 58, invalid 17, API error 0 (failed answers 22.7%). Retried 22. Tokens: 23,340 total, 311 per record (prompt 16,400, completion 6,940, cached 100,637). Time 103 s, 1.4 s per record.

**0 of 8 cells pass** on the answered representative records.

| Cell | Positives | TP | FP | FN (no answer) | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| review/payment_stuck | 5 | 4 | 0 | 1 (1) | 100% (51%–100%) | 80% (38%–96%) | insufficient evidence |
| review/home_navigation | 5 | 3 | 0 | 2 (2) | 100% (44%–100%) | 60% (23%–88%) | fail |
| review/cashback_missing | 5 | 5 | 4 | 0 (0) | 56% (27%–81%) | 100% (57%–100%) | fail |
| review/cashback_rules | 5 | 3 | 0 | 2 (1) | 100% (44%–100%) | 60% (23%–88%) | fail |
| chat/payment_stuck | 5 | 4 | 1 | 1 (1) | 80% (38%–96%) | 80% (38%–96%) | fail |
| chat/home_navigation | 5 | 3 | 1 | 2 (2) | 75% (30%–95%) | 60% (23%–88%) | fail |
| chat/cashback_missing | 5 | 2 | 2 | 3 (3) | 50% (15%–85%) | 40% (12%–77%) | fail |
| chat/cashback_rules | 5 | 2 | 1 | 3 (3) | 67% (21%–94%) | 40% (12%–77%) | fail |

Enriched diagnostic set (keyword strata; not a precision or recall estimate): review/payment_stuck R - (0), FP 0 · review/home_navigation R - (0), FP 0 · review/cashback_missing R - (0), FP 0 · review/cashback_rules R - (0), FP 0 · chat/payment_stuck R - (0), FP 0 · chat/home_navigation R - (0), FP 0 · chat/cashback_missing R - (0), FP 0 · chat/cashback_rules R - (0), FP 0

Paired errors on the same representative records (only one of the two right):

| Cell | only rules v1.1 right | only GigaChat right | only TF-IDF word+char (out-of-fold) right | only GigaChat right |
|---|---|---|---|---|
| review/payment_stuck | 1 | 0 | 1 | 0 |
| review/home_navigation | 2 | 0 | 1 | 0 |
| review/cashback_missing | 4 | 0 | 4 | 1 |
| review/cashback_rules | 2 | 0 | 2 | 0 |
| chat/payment_stuck | 2 | 3 | 1 | 1 |
| chat/home_navigation | 3 | 0 | 3 | 0 |
| chat/cashback_missing | 5 | 0 | 5 | 0 |
| chat/cashback_rules | 4 | 0 | 3 | 1 |

## minimal · GigaChat-2-Max · {"max_tokens": 512, "temperature": 0.1}

Answered 75 development records (75 of 1927 representative; partial, so no verdict). Valid 71, invalid 4, API error 0 (failed answers 5.3%). Retried 7. Tokens: 11,061 total, 147 per record (prompt 6,502, completion 4,559, cached 79,950). Time 122 s, 1.6 s per record.

**0 of 8 cells pass** on the answered representative records.

| Cell | Positives | TP | FP | FN (no answer) | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| review/payment_stuck | 5 | 5 | 0 | 0 (0) | 100% (57%–100%) | 100% (57%–100%) | insufficient evidence |
| review/home_navigation | 5 | 5 | 1 | 0 (0) | 83% (44%–97%) | 100% (57%–100%) | fail |
| review/cashback_missing | 5 | 5 | 4 | 0 (0) | 56% (27%–81%) | 100% (57%–100%) | fail |
| review/cashback_rules | 5 | 4 | 0 | 1 (0) | 100% (51%–100%) | 80% (38%–96%) | insufficient evidence |
| chat/payment_stuck | 5 | 4 | 2 | 1 (1) | 67% (30%–90%) | 80% (38%–96%) | fail |
| chat/home_navigation | 5 | 3 | 1 | 2 (2) | 75% (30%–95%) | 60% (23%–88%) | fail |
| chat/cashback_missing | 5 | 5 | 2 | 0 (0) | 71% (36%–92%) | 100% (57%–100%) | fail |
| chat/cashback_rules | 5 | 5 | 1 | 0 (0) | 83% (44%–97%) | 100% (57%–100%) | fail |

Enriched diagnostic set (keyword strata; not a precision or recall estimate): review/payment_stuck R - (0), FP 0 · review/home_navigation R - (0), FP 0 · review/cashback_missing R - (0), FP 0 · review/cashback_rules R - (0), FP 0 · chat/payment_stuck R - (0), FP 0 · chat/home_navigation R - (0), FP 0 · chat/cashback_missing R - (0), FP 0 · chat/cashback_rules R - (0), FP 0

Paired errors on the same representative records (only one of the two right):

| Cell | only rules v1.1 right | only GigaChat right | only TF-IDF word+char (out-of-fold) right | only GigaChat right |
|---|---|---|---|---|
| review/payment_stuck | 0 | 0 | 0 | 0 |
| review/home_navigation | 1 | 0 | 1 | 1 |
| review/cashback_missing | 4 | 0 | 4 | 1 |
| review/cashback_rules | 1 | 0 | 1 | 0 |
| chat/payment_stuck | 3 | 3 | 2 | 1 |
| chat/home_navigation | 3 | 0 | 3 | 0 |
| chat/cashback_missing | 2 | 0 | 2 | 0 |
| chat/cashback_rules | 1 | 0 | 1 | 2 |

## minimal · GigaChat-3-Lightning · {"max_tokens": 512, "temperature": 0.1}

Answered 75 development records (75 of 1927 representative; partial, so no verdict). Valid 63, invalid 12, API error 0 (failed answers 16.0%). Retried 18. Tokens: 16,485 total, 220 per record (prompt 12,651, completion 3,834, cached 93,217). Time 67 s, 0.9 s per record.

**0 of 8 cells pass** on the answered representative records.

| Cell | Positives | TP | FP | FN (no answer) | Precision (95% CI) | Recall (95% CI) | Verdict |
|---|---|---|---|---|---|---|---|
| review/payment_stuck | 5 | 3 | 0 | 2 (1) | 100% (44%–100%) | 60% (23%–88%) | fail |
| review/home_navigation | 5 | 1 | 1 | 4 (1) | 50% (9%–91%) | 20% (4%–62%) | fail |
| review/cashback_missing | 5 | 2 | 3 | 3 (3) | 40% (12%–77%) | 40% (12%–77%) | fail |
| review/cashback_rules | 5 | 1 | 0 | 4 (2) | 100% (21%–100%) | 20% (4%–62%) | fail |
| chat/payment_stuck | 5 | 1 | 0 | 4 (1) | 100% (21%–100%) | 20% (4%–62%) | fail |
| chat/home_navigation | 5 | 0 | 0 | 5 (2) | - (-–-) | 0% (0%–43%) | insufficient evidence |
| chat/cashback_missing | 5 | 2 | 1 | 3 (1) | 67% (21%–94%) | 40% (12%–77%) | fail |
| chat/cashback_rules | 5 | 2 | 0 | 3 (1) | 100% (34%–100%) | 40% (12%–77%) | fail |

Enriched diagnostic set (keyword strata; not a precision or recall estimate): review/payment_stuck R - (0), FP 0 · review/home_navigation R - (0), FP 0 · review/cashback_missing R - (0), FP 0 · review/cashback_rules R - (0), FP 0 · chat/payment_stuck R - (0), FP 0 · chat/home_navigation R - (0), FP 0 · chat/cashback_missing R - (0), FP 0 · chat/cashback_rules R - (0), FP 0

Paired errors on the same representative records (only one of the two right):

| Cell | only rules v1.1 right | only GigaChat right | only TF-IDF word+char (out-of-fold) right | only GigaChat right |
|---|---|---|---|---|
| review/payment_stuck | 2 | 0 | 2 | 0 |
| review/home_navigation | 5 | 0 | 4 | 0 |
| review/cashback_missing | 6 | 0 | 6 | 1 |
| review/cashback_rules | 4 | 0 | 4 | 0 |
| chat/payment_stuck | 2 | 1 | 2 | 0 |
| chat/home_navigation | 5 | 0 | 5 | 0 |
| chat/cashback_missing | 4 | 0 | 4 | 0 |
| chat/cashback_rules | 3 | 0 | 1 | 0 |
