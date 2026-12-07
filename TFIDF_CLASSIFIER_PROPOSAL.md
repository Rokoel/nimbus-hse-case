# Proposal for a local TF-IDF classifier for Nimbus

**Decision proposed:** trial a local, multi-label TF-IDF classifier as the next candidate. Start with a controlled comparison against the existing word-based model, then add character features and adjudicated examples where the current models miss complaints. Keep rules v1.1 available as the baseline. Promote a candidate only after it meets the product gates. If TF-IDF fails on adequate evidence, evaluate GigaChat as the next classifier.

## Starting point

Rules v1.1 were scored on 400 store reviews and 400 support chats. Fractions below are true positives divided by labeled positives (recall). Every cell had observed precision of 100% against provisional stand-in labels. Acceptance requires at least 90% precision, 80% recall and 20 labeled positives in **each** topic/source cell. [Audited scorecard](https://github.com/Rokoel/nimbus-hse-case/blob/3612ee5a637807d012df3cb4109d7af7db8bd147/evaluation/results/scorecard.md)

| Topic | Store reviews | Support chats |
|---|---|---|
| Stuck payment | **Fail** · 9/12 (75.0%) | **Fail** · 14/20 (70.0%) |
| Home navigation | **Pass** · 22/22 (100%) | **Insufficient evidence** · 14/16 (87.5%) |
| Missing cashback | **Insufficient evidence** · 4/4 (100%) | **Pass** · 20/24 (83.3%) |
| Cashback-rule complaints | **Pass** · 31/34 (91.2%) | **Fail** · 5/11 (45.5%) |

The earlier TF-IDF experiment already used word unigrams and bigrams, four logistic regression classifiers and thresholds selected by grouped inner cross-validation. On 1,200 development records it missed a precision or recall target in seven of eight cells. For stuck payments, precision/recall was 86%/46% in reviews and 87%/90% in chats. For cashback-rule complaints, recall was 41% in reviews and 30% in chats. Combining all rule and model positives also pushed precision below target in two cells. Those measurements used older labels and different records from the table above. Compare candidates side by side on identical development partitions before drawing a conclusion. [Prior experiment](evaluation/results/candidates.md) · [Existing implementation](evaluation/compare_candidates.py)

## 1. Prepare labels and protect the final evaluation

- Complete the 68-record human spot-check under the frozen v1.1 codebook. Record human judgments independently of model output. Use the disagreement-heavy sheet to diagnose boundaries. Its agreement rate cannot estimate population accuracy.
- Before relabeling training data, adopt a versioned codebook. Proposed boundaries for the team to ratify: a pending-cashback timing question needs explicit evidence of a shortfall or delay for the missing-cashback topic. A payment returned after a week qualifies as stuck when the text identifies delayed payment funds. A generic receipt-download question is a how-to request. A missing receipt feature on a redesigned Home screen can qualify as navigation trouble. Preserve previous labels and reviewer reasons.
- Treat the inspected v1 and v2 benchmarks as development history. Reuse an item for training only after reconciling its labels to the chosen codebook. Record label provenance, source, topic set, record ID and normalized template group. Put exact and close template variants in one partition across both sources. IDs alone cannot prevent repeated wording from leaking across folds.
- Before further tuning, reserve an untouched representative sample with a sampling manifest. Start with the planned 400 records per source, then plan the size using development prevalence so rare topics can reach 20 positives. Any extension must follow a predeclared sampling rule. A separate enriched set can diagnose rare phrasing; report its results separately. An independent reviewer should retain the final labels until the model is locked. Previously unseen records from this pack can establish same-period performance only if their independence is demonstrable. A later-period claim needs a new export.

## 2. Train a model that can recognize several issues in one comment

Use one sparse feature matrix and four binary L2-regularized logistic regressions. Train on both sources, retaining source for calibration and reporting. Independent topic scores allow the same chat to describe both a payment delay and missing cashback. A scikit-learn training pipeline is a practical option; pin its dependencies and keep training separate from the offline demo launcher.

| Experiment | Implementation | Question it answers |
|---|---|---|
| Reproduced baseline | Run the existing word 1–2 gram model on fixed grouped folds. Record out-of-fold predictions for every record/topic. | How much does a change add over the implementation already in the repo? |
| Word + character features | Add within-word character 3–5 grams, sublinear term frequency and L2 normalization. Fit vocabulary and inverse document frequencies on each training fold only. Preserve negation and comparison words such as “never”, “used to” and “less”. | Do misspellings and wording variants become recognizable without labeling unrelated complaints? |
| Label and feature checks | Compare word-only, character-only and combined features under the same split. Try a short, declared grid of regularization strengths and class weights. Evaluate a normalized money/number token as a separate variant. | Do gains come from meaningful phrasing and consistent labels? Amounts alone must not trigger cashback complaints. |

Use the original redacted comment as the main input. Avoid record IDs, reviewer notes, dates and release IDs as predictors. Include development counterexamples such as pending verification, an ordinary refund, a neutral cashback timing question and a receipt request. Include multi-issue positives in both sources. Keep empty comments in the digest denominator and return the existing empty-text status.

## 3. Choose thresholds and control analyst effort

Use five outer folds grouped by text template and inner grouped folds to select features, regularization and thresholds. Publish the distinct positive groups available for each topic in each fold. Sparse groups can make a threshold appear reliable by chance.

For each topic, select the threshold with the highest recall that maintains the precision target on inner held-out predictions. Test source-specific thresholds only when both sources have sufficient calibration examples; otherwise use the shared topic threshold and continue to evaluate each source separately. If no threshold meets both quality gates, report that cell as failed. Record the score as a decision score unless calibration has been validated.

Below the acceptance threshold, keep ambiguous cases searchable. Select an uncertainty band using development errors and the actual weekly audit budget. An abstention on a true complaint counts as a false negative. Sample uncertain, assigned and unassigned records from both sources, keeping the combined queue at or below 120 records per week. Time a reviewer doing the work to check the separate three-hour limit.

## 4. Integrate the candidate into the product

| Component | Proposed change and acceptance check |
|---|---|
| Training and evaluation | Extend the candidate harness in `evaluation/`. Write the split manifest, codebook and label hashes, dependency versions, feature settings, thresholds, per-cell counts and out-of-fold predictions. Reproduce the baseline and each comparison from a clean checkout. |
| Offline inference | Add a classifier alongside `nimbus/classify.py` with the same topic IDs and residual-status contract. Export the fitted vocabulary, IDF, coefficients, intercepts and thresholds as a versioned artifact. If training uses scikit-learn and inference uses the standard library, test feature values, scores and final decisions against the training pipeline, including Unicode, typos, empty input and threshold ties. |
| Evidence and editions | Store record ID, topic, model/version hash, score and applied threshold with the assignment. Show the original quote and, where possible, the positively weighted words that contributed most. Describe those as model features; do not present them as matched rules. Freeze evidence and assignments with the edition, preserve analyst corrections, and publish revised editions explicitly. |
| Rollout and rollback | Score historical weeks in a separate candidate run. Compare with rules v1.1 by source, topic, changed records and audit minutes. Include the model artifact and preprocessing in the rebuild fingerprint. Verify offline startup and rollback to the prior candidate while retaining published decisions and quotes. |

## 5. Decide whether to ship TF-IDF or evaluate GigaChat

1. **Development decision.** Compare rules v1.1, the earlier TF-IDF baseline and the proposed model on the same labels and folds. Publish TP, FP, FN, precision, recall, positive support and uncertainty intervals for all eight cells. Inspect paired errors for the weakest cells and check for regressions in the three currently passing cells. If adequate development evidence still shows a failed cell after the declared experiments, stop tuning TF-IDF and evaluate GigaChat. If positive support is too low, collect labels first. Changing models cannot resolve missing evidence.
2. **Locked release test.** If the local candidate qualifies on development data, lock the artifacts, thresholds and sampling manifest. Score the untouched representative sample once. Require every cell to meet 90% precision, 80% recall and the 20-positive support floor. Verify that every published numerator still opens exactly its quote list, a rebuild preserves old editions and decisions, and incomplete weeks remain held. Rerun the local benchmark at 12 concurrent readers (p95 ≤2 seconds) and the 4,350-record/hour throughput target.
3. **GigaChat contingency.** If TF-IDF fails, trial GigaChat with the same four topics, codebook, independent labels and per-source gates. Pin the available model identifier and prompt version. Request structured topic IDs and verbatim supporting spans; validate the IDs and spans before accepting output. Measure errors, abstentions, request latency, retry rate and cost per weekly batch. Use approved redacted inputs for any external call. For an offline demo, cache versioned predictions and disclose replay mode. On an unavailable service or invalid response, retain the last verified edition and surface the affected records. A final sample inspected after a TF-IDF failure is consumed; reserve separate fresh evidence before claiming GigaChat passes.

**Definition of done:** a reproducible candidate comparison, locked inference artifact, independently labeled final scorecard, verified build and drilldowns, and a recorded ship/hold decision. The classifier experiment addresses classification quality. Live delivery, adoption, handover, analyst time and backup/restore retain their own acceptance checks.
