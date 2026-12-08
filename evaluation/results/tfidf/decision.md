# Decision on the TF-IDF candidate

**Hold. The TF-IDF model is not promoted, the released classifier stays rules v1.1, and the reserved final
sample stays unscored.** This follows the rule in `TFIDF_CLASSIFIER_PROPOSAL.md`, step 5.1, applied to the
declared experiments in `comparison.md`.

## What the development comparison shows

Out-of-fold, on 1,000 representative reviews and 1,000 representative chats (labels reconciled to codebook v1.2,
5 outer folds grouped by template):

| Cell | Rules v1.1 (optimistic: written after reading these records) | TF-IDF word + char (proposed) |
|---|---|---|
| Reviews · payment stuck | 100% / 79% (28) **fail** | 89% / 89% (28) **fail** |
| Reviews · home navigation | 100% / 95% (60) pass | 91% / 85% (60) pass |
| Reviews · missing cashback | 100% / 100% (14) insufficient | 86% / 86% (14) **fail** |
| Reviews · cashback rules | 100% / 95% (61) pass | 96% / 85% (61) pass |
| Chats · payment stuck | 100% / 77% (56) **fail** | 98% / 86% (56) pass |
| Chats · home navigation | 100% / 100% (28) pass | 93% / 100% (28) pass |
| Chats · missing cashback | 95% / 98% (42) pass | 95% / 95% (42) pass |
| Chats · cashback rules | 100% / 71% (21) **fail** | 95% / 86% (21) pass |

Precision / recall (labeled positives). The model passes 6 of 8 cells. It recovers the recall the rules lack
(chat payments 77% → 86%, chat cashback rules 71% → 86%, review payments 79% → 89%) and pays for it with
precision below 100% everywhere. In two cells that the rules pass, the model is right less often than the rules
(review home navigation: 12 records only the rules get right, 1 only the model; review cashback rules: 11 vs 3).
The rules' numbers on these records are optimistic, so this comparison favours them.

## Why it is a hold

1. **Reviews · payment stuck fails with adequate support.** Precision is 89% (25 of 28; 95% CI 73–96%) on 28
   positives in 28 distinct template groups. The proposal: *"If adequate development evidence still shows a failed
   cell after the declared experiments, stop tuning TF-IDF and evaluate GigaChat."* The miss is small, but
   moving the threshold or the grid until it clears 90% on these same records would fit the development set,
   and the declared experiments are done.
2. **Reviews · missing cashback has 14 positives** (12 groups; one or two groups in four of the five folds). *"If positive
   support is too low, collect labels first. Changing models cannot resolve missing evidence."*
3. **The pack limits any final claim.** The reserved sample (`evaluation/data/splits_final.json`) holds every
   untouched chat left in the pack: 430. At development prevalence, chat home navigation and chat cashback rules
   reach 20 positives with probability 12% and 1%. A passing verdict in all eight cells needs a new export.

The reserved final sample has never been labeled. TF-IDF 1.0.0 did score 1,418 reserved texts, unlabeled, while
sizing its uncertainty band; 1.1.0 sizes the band without them, and the reserve is now frozen with a lock
(`evaluation/results/locks/final_reserve.lock`). It can serve a GigaChat candidate's single locked test.

## What is ready

* Development labels under codebook v1.2 with provenance (`evaluation/data/labels/dev_v1.2_*`): 2,000
  representative records reconciled from the v1 and v2 sets, 587 enriched records, two readings for every non-empty item,
  a third reader for 43 differences.
* The comparison harness with fixed grouped folds, out-of-fold predictions for every record, topic and candidate,
  the manifest (label, codebook and split hashes, dependency versions, settings, chosen parameters and
  thresholds per fold), and paired errors (`evaluation/results/tfidf/`).
* A stdlib inference module and a versioned artifact (`nimbus/tfidf.py`, `nimbus/models/tfidf.json`) that
  match scikit-learn to 12 decimal places on features and 9 on scores (`tests/test_tfidf.py`). Model 1.1.0
  applies what the comparison evaluated: payment_stuck has one threshold per source (0.60 for reviews, 0.68 for
  chats), because both sources have at least 20 positive template groups; the other topics share one. The
  uncertainty band (0.5 × threshold) is sized on the weekly samples without any reserved ID.
* Product integration as a candidate: `python run.py --classifier tfidf` runs in its own database; assignments
  store the score, threshold, model version and top features, shown as model features, not rules; the artifact is
  in the rebuild fingerprint; switching back keeps every edition, quote and decision.
* A candidate run on all 52 weeks (`candidate_run.md`): audit queue 55–92 records a week, at most 15 unresolved
  sampled records a week (the uncertainty band fits the near-miss audit stratum). The model and the rules disagree
  on 819 (record, topic) pairs out of 44,573 records; 681 of them only the model assigns.

## Next steps

1. Done: the team ratified codebook v1.2 (`CODEBOOK_V1_2_DECISION_RU.md`). The spot-check was read by a second
   model reader, Codex, not a human (`evaluation/results/spotcheck_v2_codex.md`): 56 of 68 identical; all 12
   differences are topics the app missed and Codex also does not see.
2. More review labels with missing cashback: enriched records for training, and the declared extension of the
   reserved review sample (1,970 records) for evaluation.
3. GigaChat trial (proposal 5.3; harness ready in `evaluation/gigachat_trial.py`, see
   `CODEBOOK_V1_2_RESPONSE_RU.md`), which needs from the team: API access and approval to send the cleaned texts;
   a pinned model identifier and prompt version; structured output with topic IDs and verbatim spans, validated
   before use; a measurement of errors, abstentions, latency, retries and cost per weekly batch; and for the demo,
   cached versioned predictions shown in replay mode. On service failure the digest keeps the last verified
   edition and lists the affected records. It is compared on the same development folds first, and scored once on
   the reserved sample only if it qualifies there.
4. A later export for any claim beyond the pack's period, and for the two chat cells the pack cannot fill.
