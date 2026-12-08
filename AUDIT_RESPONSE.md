# Response to the prototype acceptance audit

The audit ([`PROTOTYPE_AUDIT.md`](PROTOTYPE_AUDIT.md)) failed the first prototype (commit `c0d685e`). This
revision fixes every defect it lists and re-runs the checks it asks for. **The release decision rule is still not
met**: three classification cells fail on fresh evidence, two are unproven, and the live operating criteria are
unverified. The new scorecard is [`evaluation/results/scorecard.md`](evaluation/results/scorecard.md).

*This page records the state when the audit was answered. Later work: the spot-check sheet was read by a second
model reader ([`spotcheck_v2_codex.md`](evaluation/results/spotcheck_v2_codex.md)); the TF-IDF candidate
([`TFIDF_RESPONSE.md`](TFIDF_RESPONSE.md)); codebook v1.2 and the GigaChat trial
([`CODEBOOK_V1_2_RESPONSE.md`](CODEBOOK_V1_2_RESPONSE.md)).*

## Findings

| Priority | Finding | What changed | Check |
|---|---|---|---|
| Blocker | Rebuild rewrites history | Snapshots, members, assignments, counts, audit items, corrections and decisions are never deleted by a rebuild. Each edition freezes its records' text, statuses, partial evidence and matched spans, so its quotes no longer depend on the live tables. The rebuild is staged in a separate file, carries the preserved tables over, builds only missing weeks, and replaces the live file only when complete. Databases from the first prototype are upgraded in place, editions included. (`nimbus/build.py`, `nimbus/db.py`, `nimbus/digest.py`, `nimbus/web.py`) | `RebuildKeepsHistory`: decisions on two editions, rebuild twice, compare snapshot IDs, quote lists and decision links; an interrupted rebuild leaves the live database readable. Upgrade checked on a database built by `c0d685e` with a revised edition and a decision. |
| Blocker | Feed completeness used volume as a proxy for elapsed time | Each import batch records its declared coverage window (from the pack README; a real export declares its own). An edition needs every feed to declare coverage through the end of its week. The volume comparison is kept as a second, anomaly check and is skipped without an 8-week history. A held week with no verified edition shows only the hold reason, its checks and the operator actions, no numbers. (`nimbus/ingest.py`, `nimbus/digest.py`, `nimbus/web.py`) | `Publication`: partial first week held; January partial weeks held even where volume looks normal; complete low-volume week published; replay after the late export arrives publishes; a held week without a verified edition shows no shares. |
| Blocker | Payments recall | Codebook v1.1 settles the disputed boundaries (confirmation requests, payee non-receipt or slow arrival, money held after a failed payment, clutter and disappeared items on Home, pending-cashback shortfalls). Both rule bugs are fixed (negation window crossed a sentence; saved billers were excluded). Rules v1.1 add PS8–PS12, HN12–HN14, CM5–CM6, CR10. Candidates were compared on grouped development folds, v1.1 was locked, and a fresh test was labeled and scored once. The Payments finding is qualified on screen. | The two known-failure tests now pass without `expectedFailure`. Fresh test v2: payment stuck **recall 75% (reviews) and 70% (chats), precision 100%: still fails.** Every share carries a chip with its measured recall, e.g. *recall 75% on test · undercounts*. |
| High | Frozen and pilot scores shared mutable provenance | Every scoring writes an immutable run record (`evaluation/results/runs/`) with its own code+rules, codebook, label, split and pack hashes, Python version and time. Locked test sets refuse other rules unless `--rescore-consumes-benchmark` is given. The report is composed from the designated run of each set. v1 results were converted without rescoring. (`evaluation/evaluate.py`) | `tests/test_evaluation.py`: a pilot run with changed rules leaves the frozen test's run file byte-identical and its report section unchanged; a locked test refuses changed rules. |
| High | Build cache missed classifier, importer and dictionary changes | The fingerprint hashes the pack, every package file that changes derived data (`ingest.py`, `classify.py`, `digest.py`, `build.py`, `db.py`, `config.py`, `taxonomy.json`, `real_words.txt`, `__init__.py`) and the app version. Frozen editions keep their evidence after a rules change. | `Units.test_fingerprint_covers_every_input_that_changes_derived_data` changes each input in a temporary copy. |
| High | Removing the last topic left a record outside the breakdown | A record whose topics were all removed by an analyst gets the residual *topic removed by an analyst*. The *Every count opens to its quotes* check also verifies that topic plus residual records equal the denominator. | `CompositionAndEditions`: add, remove, reversal; the composition always sums to the sample. |
| High | One supported issue hid uncertainty about a second | The classifier records partial evidence for every unsupported topic, also when another topic is supported. Such records enter the audit near-miss stratum; the queue stays within 120 (52–96 a week). The audit page shows unresolved records separately from queue size. | `Units.test_supported_topic_does_not_hide_partial_evidence_for_another`. |
| Medium | Record-page links for different editions opened the same page | Links carry `?edition=N`, and the digest renders that edition with a banner when it is not the latest. | `CompositionAndEditions.test_record_page_links_open_the_exact_edition`: edition 1 shows 28 of 400, edition 2 shows 29. |
| Medium | Hold banner claimed Product Ops was notified | The banner states the action required and says the prototype sends no notifications. | Asserted in `Publication.test_replay_after_the_late_export_arrives`. |
| Medium | 100% share raised StopIteration in the chart | The axis ceiling now reaches 100%. | `Units.test_charts_handle_empty_zero_full_and_multi_week_series`. |
| Lower | Digest overflowed narrow screens | Wide tables scroll inside their own container; header, navigation, search and the decision form wrap below 760 px. | Measured with Chrome at 390, 1024 and 1366 px: no page is wider than the viewport, and navigation, evidence and decision controls are reachable. |

## Classifier plan

1. **Reference labels.** Codebook v1.1 with an adjudication section. Fresh test: two independent blind stand-in
   readers per item, a third for the 8 disagreements; topic agreement 796 of 800, Cohen's κ 0.97–1.00 per topic.
   All readings are kept. v1 results are kept as history. A human spot-check sheet covers every record where the
   app and the label disagree (`spotcheck_v2.csv`); it is not filled in yet, so the labels stay provisional.
2. **Candidates on development data.** [`candidates.md`](evaluation/results/candidates.md): rules v1.0, v1.1,
   TF-IDF + logistic with per-topic thresholds and abstention, and a hybrid, on 5 folds grouped by template. No
   oversampling was used. TF-IDF missed a target in 7 of 8 cells. An LLM candidate was not run (no fixed model,
   cost or offline plan yet).
3. **Lock before scoring.** Rules v1.1 hash `0dfc7ee9484cfdb7` was pre-registered
   (`results/locks/rules_v1.1_prereg.json`) before any fresh label was merged or read. Unresolved records are
   reported apart from the audit sample size.
4. **Fresh evidence.** 400 reviews + 400 chats never read in development. The pack has no period after the
   pilot weeks, so the fresh test comes from the pilot period, minus the v1 pilot sample. Sparse cells are reported
   as *insufficient evidence* with intervals. 3 of 8 cells pass.
5. **Operating and product checks on the same candidate.** Clean launch, drilldowns, correction → revised edition
   → rebuild, late-feed recovery, latency and throughput were re-run: [`scorecard.md`](evaluation/results/scorecard.md).
   Analyst minutes, handover, freshness, schedule, adoption, retention and restore are listed there as unverified.

## What would move the decision

- A rules v1.2 for the causes in [`known_failures.md`](evaluation/results/known_failures.md), with three codebook
  decisions for the team first (V2, V3, V6). Then another untouched labeled sample: the v2 test is consumed.
- Enough positives per cell: for the thin cells (4–16 positives), a larger or enriched labeled sample, reported
  separately from representative estimates.
- A filled human spot-check of the stand-in labels.
- A live pilot log for the operating criteria.
