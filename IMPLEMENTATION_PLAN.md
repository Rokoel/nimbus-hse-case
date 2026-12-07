# Nimbus weekly feedback digest

## What the prototype should let a lead do

Open a completed week, compare the share of store reviews and support chats mentioning a specific complaint, inspect the comments behind each count, and record a decision to act, investigate or defer. The first demonstration should follow a Payments lead investigating stuck payments. The same workflow should handle Home navigation and Loyalty complaints. Release dates and observed app versions give the lead context for an investigation. They cannot establish what caused a change.

The deliverable is an English-language, laptop-hosted web app and its reproducible HW6 repository. The presentation PDF and video are separate. The first implementation uses explicit rules. A switch to a learned classifier would be a later decision based on measured failures.

## Design inputs

| Source in the Nimbus folder | Decision it informs |
|---|---|
| [Case](materials/Case%206%20-%20Nimbus.pdf) and [brief](materials/brief-06-shevelev.pdf) | Give the Director and 12 leads shared, inspectable evidence. Count feedback records. Customer identities are unavailable. |
| [Research report](materials/report-06-shevelev.pdf) and [pitch](materials/pitch-06-team6.pdf) | Start with reviews and chats, preserve source differences, record team responses and make a backup operator able to run the digest. |
| [Holst board](materials/architecture-06-team6.holst), Team 6 frame | Start with Design A. Sample by source, preserve quote IDs, join observed versions, publish a verified snapshot and cap analyst effort. Use the board's later operating-cost model. |
| [Data pack](materials/case-06-nimbus-data.zip) | Use Nimbus pack v1. Its README defines fields, changing sampling rates, date ranges and the limits of the historical labels. |
| [HW6 assignment](materials/HW6%20-%20Demo%20Day.pdf) | One-command launch, typical/hard/failure demo, frozen test set, versioned results with counts, known failures grouped by cause and documented stand-ins. |

## Classification contract

The unit of classification is one review or chat. A topic names a concrete issue that a team could investigate. Each record can support several topics, once per topic. Keep the original Support category alongside the derived topics. It describes how an agent closed the chat and may cover only one issue in the text.

1. **Define each topic.** Write its ID, owner, plain-English inclusion and exclusion criteria, positive and negative examples, and related topics that reviewers might confuse. Begin with payment stuck/pending, difficulty locating features on Home, missing cashback and complaints about cashback programme rules. Confirm the definitions and prevalence on development data before locking the priority list.
2. **Build a small topic-specific phrase list.** Read development examples and record observed wording and spelling variants in the versioned taxonomy. For the payment topic, combine payment references with evidence of a stalled state, such as “payment is stuck in processing” or “payment stuck as pending.” Group synonyms by their role in a rule. “Pending” can also describe verification or a transfer. Adding it as a universal payment trigger would contaminate the Payments digest. Each new phrasing comes with a positive example and a nearby counterexample.
3. **Match evidence in context.** Normalize case, whitespace and common punctuation while preserving the original quote and its text offsets. Match within clauses using tested patterns. Handle negation, questions and reports of recovery according to the topic definition. An inquiry asking how to make a payment alone provides no evidence of a stuck payment. A question asking how to release an already stuck payment does. Star ratings and release proximity cannot establish a topic.
4. **Record each decision.** Save record ID, topic, rule ID, matched span and taxonomy version. Support tags can corroborate an assignment. A broad tag alone cannot justify a narrower issue. Preserve multiple supported issues even if the agent chose one category. Keep partial coverage visible when a second complaint is unresolved.
5. **Expose uncertainty.** Distinguish an identifiable issue with insufficient evidence, a concrete complaint outside the codebook, and a record with no actionable issue stated. Preserve empty review text as its own observable condition. Leave unsupported topics unassigned. Include these records in the stated all-record denominator and display their counts so a low complaint share can be interpreted.

### Worked examples from the supplied data

| Record | Evidence | Expected behavior |
|---|---|---|
| rve891ae0 | “Payment stuck as pending over the weekend.” | Assign payment stuck. The evidence page shows the exact sentence and matching rule. |
| chc5da17b | A fee question about paying, followed by verification pending for ten days | Keep pending verification out of the payment count. Record unsupported topics according to codebook coverage. |
| ch9993c8b | A payment stuck in processing and a blocked card in the same chat | Recognize the payment issue despite the agent's blocked-card tag. Retain the card issue as a separate finding if supported by the codebook. |
| rvca1ad08 | A heart emoji | Count the review in the sample and mark that no actionable issue was stated. |

These are development examples because they have already informed the design. Keep them out of the frozen evaluation.

## Analyst workload and publication

Classification runs without waiting for individual sign-off. Uncertain records remain searchable. Budget **120 audited records per week at 1.5 minutes each**, or three hours, as specified for Design A. Record actual review time during evaluation where available. Sample across both sources and both labeled and unresolved records. Include a random component to find confidently wrong assignments. Keep targeted investigations separate from the random audit when estimating error rates.

An analyst may correct an assignment and record the reason. Preserve the automatic prediction for evaluation. Corrections enter the next snapshot or an explicitly revised edition. A healthy digest can contain unresolved records. Hold publication when coverage or evidence checks fail, for example when a feed is missing or a count links to fewer records than it claims. Show the previous verified cutoff and the reason for the hold.

## Data pipeline and calculations

1. **Import.** Read the Nimbus ZIP directly, record source checksums and cutoffs, and validate schemas, timestamps and IDs. Stage each import, quarantine malformed rows with reasons, deduplicate by source and record ID, and make retries idempotent. Persist only the fields needed for analysis and redact identifying text before display. The pack itself is synthetic.
2. **Join metadata.** Use the supplied teams and release calendar. Join on observed structured app version and preserve missing or unmatched versions. In particular, web chats lack a structured app version. Support daily totals provide category-level context. Those totals cannot be drilled down to individual quotes in the sampled ledger, so label them separately.
3. **Select the digest sample.** Use a fixed source/week seed and stable record ordering. Target up to 400 available records per source for each digest. Use all eligible records when the historical pack supplies fewer, especially for weekly chats. Display actual sample size, period, cutoff and coverage. The separate frozen test set draws 400 records per source across an eligible period.
4. **Compute the weekly view.** For each source, divide distinct sampled records mentioning a topic by all eligible records sampled from that source. Display numerator and denominator. Topic shares may sum above 100%. Show uncertainty where the sampling design supports it, flag small slices and avoid a universal ±5-point claim. Keep raw counts alongside any estimated source volumes. For estimates, account for the original export sampling fractions (reviews 1/30 before January 2026 and 1/10 thereafter, chats 1/650) and any further digest subsampling.
5. **Freeze and publish.** Store membership IDs, assignments, counts, versions and cutoff together in one transaction. Fetch drilldowns from that snapshot. Verify the count against the complete matching ID list before publication. Keep the application's decision log keyed to the finding and snapshot.

## Proposed stack and repository structure

Use Python 3.12 with Flask and Jinja for a local browser interface, SQLite for indexed evidence and transactions, and bundled HTML/CSS with minimal JavaScript. Python's standard library handles archives, CSV, sampling and rule matching. Use pytest for regression and integration checks. Pin the tested runtime and package versions in the repository. This fits an offline presentation, makes the rules inspectable and keeps the number of moving parts small.

```text
README.md                   One-command launch, data provenance, demo and limitations
run.ps1                     Windows launcher, first-run setup and local server
requirements.txt            Exact tested dependency versions
nimbus/
  app.py                    Digest, evidence, audit and decision routes
  ingest.py                 Validate, stage, deduplicate and join metadata
  classify.py               Match clauses, apply exclusions, emit evidence
  taxonomy.json             Topic definitions, phrase groups and rule IDs
  db.py                     Tables, indexes, transactions and migrations
  digest.py                 Weekly selection, shares and snapshot validation
  templates/                Digest, evidence and audit screens
  static/                   Local styles and interactions
data/                       Nimbus-only demo inputs and checksum manifest
evaluation/
  codebook.md               Labeling instructions and adjudication procedure
  data/                     Split manifests, reference labels and provenance
  evaluate.py               Per-topic and per-source counts and metrics
  results/                  Results table, versions, pilot comparison and errors
tests/                      Rule, import, aggregation and clean-launch checks
```

The database should distinguish source records, import batches, release metadata, automatic assignments, audited corrections, digest membership and lead decisions. Unique keys on source/record ID and snapshot/record/topic prevent double counting. Keep generated databases outside the submitted source and rebuild them from versioned inputs. Package the Nimbus inputs needed for the demo so the grader can run the downloaded ZIP independently of the team's Downloads folder.

## Evaluation and pivot decision

1. Reserve development, frozen test and dated pilot partitions before tuning. Exclude prior demo examples and check for duplicate or near-identical texts across partitions. Log split method, seed, dates, source counts and known overlap limitations. Keep the simulated pilot on a distinct period with the same label definitions.
2. Freeze 400 reviews and 400 chats for the final test. Have two reviewers label independently from the written codebook, blind to predictions. Adjudicate disagreements and retain reviewer provenance. Independent reviewers are a team dependency. If unavailable, identify provisional labels and the resulting limitation explicitly. Historical team tags and the classifier's own predictions cannot validate its issue labels.
3. During development, compare precision, recall, unresolved share and review effort by source and topic. For each priority topic in each source, the Holst targets are **precision ≥90% and recall ≥80%**. Precision is TP/(TP+FP) and recall is TP/(TP+FN). A missed positive counts as an FN even if the app abstains. Show TP, FP, FN and positive support. Report undefined metrics and thin samples explicitly.
4. If development results miss a target, inspect errors by cause. Fix bounded problems such as an absent phrase or incorrect negation rule and retest on development data. If recurring language variation still depresses recall, false positives rise as synonyms expand, or measured review demand exceeds budget, document the gap and propose a classifier comparison. The Holst alternative is local TF-IDF with abstention. An LLM candidate would also need a fixed model/prompt, a measured per-run cost and an offline demo strategy. Compare candidates on identical development partitions and review budgets before selecting one.
5. Lock code, rules and threshold, then score the frozen test once. Score the held-out pilot using the same definitions. Report every miss honestly, with examples and handling. A failed final test is a reportable result. Any later tuning consumes that benchmark and needs a fresh untouched test for a new final claim.

## Build sequence and acceptance checks

| Stage | What to implement and verify | Reason |
|---|---|---|
| 1. Data and labels | Inventory pack, reconcile source counts, reserve splits, write codebook and record labeling provenance. | Protect the final evaluation before rules influence the sample. |
| 2. First working issue | Deliver payment-stuck import → rule → weekly count → exact quote list. Check re-import and excluded counterexamples. | Prove the central evidence workflow before adding topics. |
| 3. Digest and audit | Add remaining priority topics, comparisons by source, version context, corrections, lead decisions and last-good snapshot behavior. | Reproduce the weekly planning decision and its failure paths. |
| 4. Evaluation and operations | Freeze the candidate, generate both results tables and group failures by cause. Measure quote/report p95 against the board's 2-second target with 12 concurrent leads. Check replay and benchmark import against 1,450 and 4,350 records/hour. Label replay measurements and untested operational targets explicitly. | Distinguish measured prototype behavior from production assumptions. |
| 5. Demo and packaging | Rehearse a typical payment case, a difficult multi-issue chat and an observed classification failure with visible recovery. Try the documented launch command on a clean Windows setup, then restart offline. Check quote links, packaged inputs, dependency setup and absence of secrets. | Match the HW6 live-demo and archive rubric. |

For the business comparison, carry forward Design A's modeled **$11,712 build + 24 × $1,420/month = $45,792**. Keep cost assumptions separate from measured runtime, adoption and quality. The pack contains no usage logs or realized acquisition savings. Identify simulated pilot inputs and outcomes in the repository.

The handoff is a reviewed diff, the tested launch command, the evaluation table and a list of known failures. Obtain separate confirmation before committing to Rokoel/nimbus-hse-case. Verify the approved GitHub archive as repo-06-team6.zip.
