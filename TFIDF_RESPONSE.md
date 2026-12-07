# Response to the TF-IDF classifier proposal

[`TFIDF_CLASSIFIER_PROPOSAL.md`](TFIDF_CLASSIFIER_PROPOSAL.md) is implemented on branch `tfidf`, up to its
development decision. **The decision is a hold** ([`decision.md`](evaluation/results/tfidf/decision.md)): out of
fold, the proposed model passes 6 of 8 development cells, against 4 for rules v1.1 on the same (for the rules,
optimistic) records. Reviews · payment stuck fails at 89% precision with adequate support, and reviews · missing
cashback has only 14 positives. Following step 5.1, TF-IDF tuning stops there, the released classifier stays
rules v1.1, and the reserved final sample stays unscored for the next candidate.

| Proposal | What was done | Where |
|---|---|---|
| **1 · Spot-check** | Not done: it needs a human. The sheet is ready. | `evaluation/data/labels/spotcheck_v2.csv` |
| **1 · Versioned codebook** | Codebook v1.2 adopts the four proposed boundaries (pending-cashback timing needs shortfall or delay evidence; a payment returned after days counts; a generic receipt question is how-to; a receipt feature lost on the new Home can be navigation). Marked as awaiting team ratification. v1.1 is kept for the scored v2 test. | `evaluation/codebook.md`, `codebook_v1.1.md` |
| **1 · Reconcile development labels** | Every non-empty v1 item got a new blind reading under v1.2; v2 items touching a changed boundary did too; a third reader settled the 43 differences with the earlier label. Earlier labels and reasons are kept. Each row records provenance, source, topics, record ID and template group. | `evaluation/dev_labels.py`, `evaluation/data/labels/dev_v1.2_*` |
| **1 · Template groups** | Exact and close variants (greetings and common fillers dropped, word-trigram Jaccard ≥ 0.5) form one group across both sources; folds split by group. | `evaluation/templates.py` |
| **1 · Reserve a representative sample before tuning** | Reserved before any training: 400 per source as the base, with a declared extension to 1,970 reviews and all 430 remaining chats, sized from development prevalence. The manifest records that the pack cannot give chat home navigation or chat cashback rules 20 positives (probability 12% and 1%), and that 797 of its 2,293 texts repeat a template already read. Not labeled: labels come only after a candidate is locked. | `evaluation/reserve_final.py`, `evaluation/data/splits_final.json` |
| **1 · Enriched set** | 587 development records from declared keyword strata: payment, cashback and navigation wording, the proposal's counterexamples (pending verification, an ordinary refund, a neutral cashback timing question, a receipt request), plus a random stratum. Two blind readings each. Used for training and reported separately. | `evaluation/data/dev_v1.2_manifest.json` |
| **2 · Model** | One sparse matrix and four L2 logistic regressions, trained on both sources. Arms: the reproduced earlier baseline, word 1–2, char_wb 3–5, word + char (proposed), and word + char with amount and number tokens. Sublinear TF, L2 per vectorizer, vocabulary and IDF fitted per fold, no stop-word removal. Short grid: C × class weight. Pinned training dependencies, kept apart from the launcher. | `evaluation/train_tfidf.py`, `evaluation/requirements-train.txt` |
| **3 · Thresholds and effort** | 5 outer and 3 inner grouped folds. Per topic, the highest-recall threshold with ≥ 90% inner precision; one shared threshold unless both sources have ≥ 20 positive groups. Positive groups per fold are published. The uncertainty band is chosen so every week's unresolved records fit the audit queue's near-miss stratum (at most 15 a week against a capacity of 20); unresolved positives count as misses. Reviewer timing for the three-hour limit is not measured. | `results/tfidf/comparison.md`, `manifest.json` |
| **4 · Training and evaluation outputs** | Split, label and codebook hashes, dependency versions, settings, chosen parameters and thresholds per fold, per-cell counts, out-of-fold predictions for every record, topic and candidate, and paired errors. Reproduces byte for byte. | `results/tfidf/` |
| **4 · Offline inference** | `nimbus/tfidf.py`, standard library only, with the same topic IDs and residual statuses as the rules. A versioned 1.7 MB JSON artifact. It matches scikit-learn to 12 decimal places on features and 9 on scores, on 76 inputs including Unicode, typos, empty text and whitespace. Exact threshold ties are tested. | `nimbus/models/tfidf.json`, `tests/test_tfidf.py` |
| **4 · Evidence and editions** | Assignments and frozen editions store the model version, score and applied threshold, plus the positively weighted features that weighed most. These are shown as model features, not as rules, with the score labelled a decision score, not a probability. Editions freeze them; corrections and revised editions work unchanged. | `nimbus/db.py` (schema 3), `nimbus/web.py` |
| **4 · Rollout and rollback** | `python run.py --classifier tfidf` runs the candidate offline in its own database. A candidate run scores all 52 weeks and compares with rules v1.1 by source, topic, changed records, audit queue and minutes. The artifact and the classifier choice are in the rebuild fingerprint. Switching back keeps every edition, quote and decision. | `evaluation/candidate_run.py`, `results/tfidf/candidate_run.md`, `tests/test_tfidf.py` |
| **5.1 · Development decision** | Hold, with the reasons. | `results/tfidf/decision.md` |
| **5.2 · Locked release test** | Not run: the candidate did not qualify on development data. | |
| **5.3 · GigaChat** | Not run: it needs API access and approval for external calls. Prerequisites are listed in the decision. The reserved sample is still untouched, so it can serve GigaChat's single locked test. | `results/tfidf/decision.md` |

**Unchanged:** the released app still runs rules v1.1, and its locked fresh-test result stays valid. The rules
files are byte-identical (hash `0dfc7ee9484cfdb7`); the new code lives in `nimbus/tfidf.py` and
`nimbus/classifiers.py`. Databases from earlier versions upgrade on start with their editions and decisions.
Live delivery, adoption, handover, analyst time and backup/restore keep their own acceptance checks
(`evaluation/results/scorecard.md`).
