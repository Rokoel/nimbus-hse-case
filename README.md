# Nimbus · weekly voice-of-customer digest (Team 6, Case 06)

Nimbus's twelve product leads argue about whose customer quotes are representative while the store rating
slides from 4.6 to 4.2. This prototype gives them one weekly digest built from **store reviews and support chats**:
for each concrete complaint it shows the share of a random sample per source, the change since last week and the
release context. **Every number opens to the exact quotes behind it.** Leads record *act / investigate / defer*,
analysts correct mistakes, and a digest that fails its checks is held instead of published.

## Run it: one command

You need **Python 3.9 or newer**. No packages, no internet connection and no API keys are needed: the app uses
only Python's standard library and the data pack in `materials/`.

```
python run.py
```

On Windows, if `python` is not found, use `py run.py`. On macOS or Linux, use `python3 run.py` if `python` is
Python 2 or is not installed.

The first run builds a local database from `materials/case-06-nimbus-data.zip` in a few seconds. Then it opens
**http://127.0.0.1:8765/** in your browser. If the browser does not open, paste that address. Stop it with
Ctrl+C. If port 8765 is busy, the app takes the next free one and prints the address.

| Option | Effect |
|---|---|
| `python run.py --no-browser` | do not open a browser window |
| `python run.py --port 9000` | use another port |
| `python run.py --rebuild` | rebuild derived data from the pack; published editions, their quotes, corrections and decisions are kept |
| `python run.py --classifier tfidf` | run the TF-IDF candidate (not released) in its own database, `var/nimbus-tfidf.sqlite3` |
| `python run.py --classifier gigachat` | run the GigaChat candidate (not released) in its own database: replays cached answers of the frozen prompt offline and never calls the API; every week is held (see the GigaChat section) |
| `python -m unittest discover -s tests` | run the 78 tests |
| `python evaluation/evaluate.py` | rebuild the evaluation report from the stored run records (no rescoring) |
| `python evaluation/evaluate.py --set pilot_v1` | rescore a development set; locked test sets refuse changed rules |
| `python evaluation/bench.py` | rerun the operating measurements |
| `python evaluation/scorecard.py` | regenerate the acceptance scorecard (about 40 s) |
| `python3 evaluation/train_tfidf.py compare` / `export` | TF-IDF comparison and artifact; needs `pip install -r evaluation/requirements-train.txt` |
| `python evaluation/candidate_run.py` | score all weeks with the TF-IDF candidate and compare with the rules |
| `python evaluation/dev_base.py check` | verify the frozen development base (IDs, groups, folds, label and reserve hashes) |
| `python evaluation/gigachat_trial.py models` / `probe` / `run` / `report` / `freeze` | GigaChat development trial (and `cache-weeks WEEK` for the frozen candidate's demo answers); calls need the key in `GIGACHAT_CREDENTIALS` or in a file outside the repository named by `GIGACHAT_CREDENTIALS_FILE`, `GIGACHAT_CA_FILE` if the system does not trust the Russian Trusted Root CA, and the team's approval to send cleaned texts; `report` and `freeze` are offline |
| `python evaluation/spotcheck.py review v2 FILE` | summarise a second reader's spot-check sheet |

The generated database lives in `var/` and is not part of the repository. A rebuild is staged in a separate file
and switched in only when it is complete, so an interrupted rebuild leaves the working database as it was. The
database is also rebuilt when any input that changes derived data changes (pack, rules, classifier, importer,
typo dictionary, sampling settings); weeks that already have a frozen edition keep it.

## Demo: the three cases we show

These are the exact inputs we rehearse. The demo video uses the same run.

**1 · Typical: a Payments lead checks stuck payments.** Open *Weekly digest* and pick week **2026-01-19**,
the week after release R-17. *Payment stuck or not completed* is **7.0% of store reviews (28 of 400)** and
**14.3% of support chats (17 of 119)**. Click the share to see the 28 quotes, each with its matched words
highlighted, the rule that matched, the app version and the release. The chart shows that chats peaked that week
and reviews peaked a week later (10.2% in week 2026-01-26), as the Head of Support said. By the latest week
(2026-08-24) the share is 1.2% of reviews, below the Sep–Dec 2025 level of 2.3%. **Qualified:** on the fresh test
the rules found 75% of stuck-payment reviews and 70% of chats, with no false positives, so these shares undercount
and the topic fails the recall gate. The chip *recall 75% on test · undercounts* says so next to each share. The
trend supports the Payments lead's view only if the misses are spread evenly over time, which is not tested.
Record *investigate* with a reason. It appears in the *Decision log*. On the same page, *Can't find features on
Home* tells the opposite story: 0.35% of reviews in Sep–Dec 2025, 18.8% in week 2026-03-16 right after the
redesign (R-21), and still 5.8% in Jul–Aug 2026. Store reviews are the one cell where that topic passes the gate.

**2 · Hard: one chat with two problems and a misleading tag.** Search **`ch9993c8b`**: *"payment is stuck in
processing, can you push it through? On top of that, my card is blocked…"*. The Support agent closed it as
*Account access / Blocked account or card*. The digest still counts it as a stuck payment, and the evidence
shows rule PS1 and the matched span. The blocked card stays visible as the agent's tag. Other hard inputs the
rules handle: typos ("casback", "paymnet"), `DD.MM.YYYY` dates, HTML entities, and "pending" that belongs to
verification, a transfer or cashback rather than a payment (`chc5da17b`). A record that has one supported topic
and partial evidence for another lists both, and goes to the audit queue for the unresolved one.

**3 · Failure, and what happens next.** Rules v1.1 miss **`rv2a43cef`**, a fresh-test record: *"FUEL PAYMENT
FAILED AT THE PUMP. IT WENT THROUGH IN THE END, AFTER 9 NERVOUS MINUTES."* The codebook counts it as a stuck
payment; the rules have no pattern for "went through in the end" (cause V4 in `known_failures.md`). Because it
names a payment problem, the record is marked *partial evidence* and placed in the week's **Audit queue** (week
2026-08-10, stratum *near-miss*). The analyst opens it, adds *Payment stuck* with a reason, and presses **Publish
revised edition** on the digest page. Edition 2 counts 5 of 400 reviews instead of 4; edition 1 stays readable
at `/week/2026-08-10?edition=1`, and the record page links to each edition. The automatic label is kept
unchanged for evaluation. A pipeline failure works the same way: **Simulate a late Support export** creates an
edition whose Support export covers only Monday and Tuesday. That edition is **held** with the reason, the page
shows the last verified edition, and the banner tells Product Ops what to do; this prototype sends no
notifications. A week with no verified edition at all shows the hold reason and no numbers.

## Results

Gate (architecture board): **for each priority topic in each source, precision = TP/(TP+FP) ≥ 90% and recall =
TP/(TP+FN) ≥ 80%**, counted per (record, topic). A cell passes only with at least 20 labeled positives; a cell that
meets the targets on fewer is *insufficient evidence*. Pooled numbers are context only.

**Rules v1.1 on the fresh test v2: 3 of 8 cells pass, 3 fail, 2 have insufficient evidence.** Scored once,
after the rules were frozen (`evaluation/results/locks/rules_v1.1_prereg.json`, run record in `results/runs/`).

| Topic | Store reviews: P / R (positives) | Verdict | Support chats: P / R (positives) | Verdict |
|---|---|---|---|---|
| Payment stuck | 100% / 75.0% (12) | **fail** | 100% / 70.0% (20) | **fail** |
| Home navigation | 100% / 100% (22) | pass | 100% / 87.5% (16) | **insufficient evidence** |
| Missing cashback | 100% / 100% (4) | **insufficient evidence** | 100% / 83.3% (24) | pass |
| Cashback rules | 100% / 91.2% (34) | pass | 100% / 45.5% (11) | **fail** |

There were no false positives in any cell. All 24 misses are grouped by cause in
[`known_failures.md`](evaluation/results/known_failures.md): rules-change wording (9), pending-cashback questions
with frustration (4), payments returned after a week (4), "went through in the end" (4), money held for a purchase
(1) and one codebook boundary (2). Codebook v1.2, ratified afterwards, settles three causes: frustration alone is
not a missing-cashback complaint and a generic receipt question is a how-to request (there the rules' answer is
the v1.2 reading), while a payment returned after a week does count (a real miss). The other causes name rules
candidates. Nothing was changed after scoring, and the test stays scored under codebook v1.1, which its labels were
made with: a rules v1.2 needs another untouched labeled sample before it can claim a number.
[`results.md`](evaluation/results/results.md) has the intervals; the scorecard below has every gate.

**How the fresh test was made.** The v1 test was consumed: it was scored with v1.0, and its errors were read and
used to write v1.1. A new sample of 400 reviews and 400 chats was drawn from the pilot period (6 Jul – 30 Aug
2026), excluding the 400 v1 pilot records (seed `nimbus-split-v2`, `evaluation/make_fresh_test.py`). The pack has
no later period, so the fresh test and the replayed pilot share those weeks. Four blind stand-in readers labeled it
under codebook v1.1: two readers per item, splitting the sample into two halves. They agreed on the topic set for
796 of 800 items (Cohen's κ per topic 0.97–1.00). A third blind reader settled the 8 disagreements. All readings
are kept in `evaluation/data/labels/test_v2_readers.csv`. 160 of 771 non-empty texts also occur word for word in
data that was read during development.

**Candidates compared before locking** ([`candidates.md`](evaluation/results/candidates.md), development data
only, 5 folds grouped by text template): rules v1.0, rules v1.1, a local TF-IDF + logistic classifier with
per-topic thresholds and abstention, and a hybrid. TF-IDF missed a target in 7 of 8 cells (recall 30–56% in six)
and abstained on 5–7% of records. The hybrid added no true positives and lowered precision. Rules v1.1 were
locked. No LLM candidate was run before locking; the GigaChat trial came later, on development data only (below).

**History: rules v1.0 on test v1: 1 of 8 cells pass, 3 fail, 4 insufficient evidence** (one stand-in reader per
item, codebook v1.0). The earlier README reported this as a pooled per-source pass; that pooling is dropped. All
33 v1 errors, and what v1.1 did about each cause, are in the second part of `known_failures.md`.

**Acceptance scorecard** ([`scorecard.md`](evaluation/results/scorecard.md)): one row per gate with target,
observed value, sample, version and verdict. Integrity gates are checked by `tests/test_integrity.py` and
`tests/test_evaluation.py`, and all pass: rebuilds keep editions, quotes and decision links; incomplete weeks
are held; composition adds up after corrections; edition links open the right edition. **The release decision
rule is not met**: three classification cells fail and two are unproven, and the live operating criteria
(freshness and Monday schedule, adoption, backup operator, retention and restore, analyst minutes) are unverified.

Operating measurements on a laptop ([`ops_measurements.md`](evaluation/results/ops_measurements.md)):
- **Pages:** with 12 leads opening pages at once, p95 was 287 ms (target ≤ 2 s; rerun on 8 Dec 2026).
- **Import:** a full replay of the pack (import, validation, classification and 52 weekly snapshots) ran far
  above the 1,450 and 4,350 records/hour targets.

## TF-IDF candidate (second audit)

[`TFIDF_CLASSIFIER_PROPOSAL.md`](TFIDF_CLASSIFIER_PROPOSAL.md) is implemented up to its development decision;
[`TFIDF_RESPONSE.md`](TFIDF_RESPONSE.md) maps each step to its output. **Decision: hold**
([`decision.md`](evaluation/results/tfidf/decision.md)). Out of fold, on 2,000 representative development
records relabeled under codebook v1.2, a word + character TF-IDF model passes **6 of 8** cells. Rules v1.1 pass 4
of 8 on the same records, and those numbers are optimistic for the rules. The model fails reviews · payment stuck
(precision 89%, 28 positives) and reviews · missing cashback (14 positives, too few). Per the proposal, TF-IDF
tuning stops, and GigaChat was tried next (below). The released app keeps rules v1.1. The
reserved final sample (`evaluation/data/splits_final.json`) has no labels, and its manifest shows the pack
cannot give two chat cells 20 positives: that needs a new export.

## Codebook v1.2 decision and the GigaChat candidate

The team ratified codebook v1.2 and set the next steps in
[`CODEBOOK_V1_2_DECISION.md`](CODEBOOK_V1_2_DECISION.md) (Russian original:
[`CODEBOOK_V1_2_DECISION_RU.md`](CODEBOOK_V1_2_DECISION_RU.md));
[`CODEBOOK_V1_2_RESPONSE.md`](CODEBOOK_V1_2_RESPONSE.md) maps each step to its output (Russian version:
[`CODEBOOK_V1_2_RESPONSE_RU.md`](CODEBOOK_V1_2_RESPONSE_RU.md)).
* **One comparison base:** `evaluation/data/dev_base_v1.2.json` fixes the development IDs, template groups, folds
  and hashes for rules, TF-IDF and GigaChat. TF-IDF 1.1.0 now applies the source-specific thresholds the comparison
  evaluated (payment_stuck), so the comparison describes the app's candidate.
* **Reserve isolated:** the reserved final sample is frozen with a lock and per-record template flags (only 65 of
  430 chats and 437 of 1,970 reviews have wording not read in development); no reserved ID is used for labels,
  examples, thresholds or the band (`tests/test_reserve.py`).
* **GigaChat built:** the request contract, the answer validator (topic IDs, no duplicates, every quote found in
  the text, one residual when there is no topic) with up to three attempts, each failed one sent back with the
  validator's reason, a cache keyed by text, codebook, schema, prompt, model and parameters, a development trial on
  the same folds with two prompt variants, an offline report, and an offline replay candidate in the app.
* **Reserve kept out of every call:** prompt examples and the demo-week cache skip reserved IDs
  (`tests/test_gigachat.py`).
* **Spot-check:** read by a second model reader (Codex), not a human: 56 of 68 identical
  (`evaluation/results/spotcheck_v2_codex.md`).

**GigaChat trial: it does not qualify** ([`comparison.md`](evaluation/results/gigachat/comparison.md)).
GigaChat-2-Max (version 2.0.30.01, temperature 0.1) was chosen on the 60-record smoke subset, with the first prompt:
6.8% of its answers had no valid result, against 28.8% for GigaChat-2 and 20.3% for GigaChat-3-Lightning. On the
1,927 non-empty representative development records, the same records and folds as above, precision / recall
(positives):

| Cell | Rules v1.1 (optimistic) | TF-IDF (out of fold) | GigaChat, frozen prompt |
|---|---|---|---|
| Reviews · payment stuck | 100% / 79% (28) **fail** | 89% / 89% **fail** | 46% / 96% **fail** |
| Reviews · home navigation | 100% / 95% (60) pass | 91% / 85% pass | 86% / 95% **fail** |
| Reviews · missing cashback | 100% / 100% (14) insufficient | 86% / 86% **fail** | 82% / 100% **fail** |
| Reviews · cashback rules | 100% / 95% (61) pass | 96% / 85% pass | 95% / 92% pass |
| Chats · payment stuck | 100% / 77% (56) **fail** | 98% / 86% pass | 38% / 96% **fail** |
| Chats · home navigation | 100% / 100% (28) pass | 93% / 100% pass | 73% / 96% **fail** |
| Chats · missing cashback | 95% / 98% (42) pass | 95% / 95% pass | 82% / 100% **fail** |
| Chats · cashback rules | 100% / 71% (21) **fail** | 95% / 86% pass | 81% / 100% **fail** |
| Cells passing | 4 of 8 | 6 of 8 | 1 of 8 |

The prompt with labeled examples also passes 1 of 8, with more failed answers (0.5% against 0.3%), so the declared
rule froze the minimal prompt (`nimbus/models/gigachat.json`, prompt `6496135a`). GigaChat finds almost every
labeled topic, but it also calls many other payment problems stuck: 119 false stuck payments, of which by the quoted
words 28 are ticket, scanner or parking faults, 23 transfers still processing, 12 double charges and 11 declined
payments. Per record it took 1.3 s and 82 tokens beyond the cached part of the prompt; 5 of 1,940 answers stayed
invalid after three attempts. The prompt was revised once, after reading the answers on the smoke subset
(development records), and not after the full run. Under the decision rule the reserved sample stays unscored, and
the released app keeps rules v1.1. `python run.py --classifier gigachat` replays the frozen answers offline. Answers
were fetched for one week only, 2026-01-19: 484 of its 485 non-empty sampled records got a valid answer. For
`ch815fdf1` ("my cashback from the wniter campaign is missing") the model quoted "winter" three times, and the
validator accepts only quotes found in the text, so that week is held too and its page names the record and the
action. Every other week is held because its answers were never fetched. The candidate therefore publishes no week,
by design.

## Versions and stand-ins

| What | Version |
|---|---|
| App | 1.1.0 |
| Rules ("the model") | `nimbus/taxonomy.json` **v1.1.0** with `classify.py`, `ingest.py` and `real_words.txt`: code+rules SHA-256 prefix **`0dfc7ee9484cfdb7`** (in each run record). History: v1.0.0, `aaf1e5ae73c9647f` |
| Codebook | `evaluation/codebook.md` **v1.2** (ratified in `CODEBOOK_V1_2_DECISION_RU.md`; used for the development labels); `codebook_v1.1.md` labeled the fresh test v2; `codebook_v1.0.md` labeled test v1 |
| TF-IDF candidate | `nimbus/models/tfidf.json` model 1.1.0 (word 1–2 + char_wb 3–5, four logistic regressions; source-specific thresholds for payment_stuck); not released |
| GigaChat candidate | `nimbus/models/gigachat.json`: GigaChat-2-Max (2.0.30.01), minimal prompt from codebook v1.2 (SHA-256 prefix `6496135a`), answer schema v1 (`b0e790fd`), repair turn `03472769`, temperature 0.1; answers in `nimbus/models/gigachat_cache.jsonl`; not released: 1 of 8 development cells pass |
| Data | Nimbus data pack v1, `materials/case-06-nimbus-data.zip`, SHA-256 `c1ae5e5c6b57…` (full value in `evaluation/data/splits.json`) |
| Splits | fresh test: seed `nimbus-split-v2`, `evaluation/data/splits_v2.json`; v1 test and pilot sample: seed `nimbus-split-v1`, `splits.json` |
| Evaluation runs | one immutable JSON per scoring in `evaluation/results/runs/`, with its own code, rules, codebook, label, split and pack hashes, Python version and time; locks in `results/locks/` |
| Runtime | Python standard library only; tested from a clean copy on Python 3.9.6, 3.12 and 3.14 (macOS) |

The prototype stands in for parts of a real pilot. Each stand-in is listed here.

| Real thing | Stand-in in this repository |
|---|---|
| Two independent human reviewers with adjudication | **Claude stand-in readers.** Fresh test v2: four separate Claude agents (D, E on one half; F, G on the other), each seeing only the codebook v1.1 (now `evaluation/codebook_v1.1.md`; it was `codebook.md` then) and the texts, with no rules, ratings, Support tags, dates or predictions. A fifth settled the disagreements under the same constraints, seeing the two readings and their notes. The rules were frozen before any of these labels was opened. Test v1 and the pilot sample were labeled by three earlier agents (A, B, C), one per item. The v2 spot-check sheet (`evaluation/data/labels/spotcheck_v2.csv`, 68 records including every record where the app and the label disagree) was read by a second model reader, Codex (`spotcheck_v2_codex.csv`; summary in `evaluation/results/spotcheck_v2_codex.md`): 56 of 68 identical. No human has read the labels, so they stay provisional; `spotcheck_50.csv` for v1 is unfilled. |
| A live pilot with Nimbus users | The **last 8 complete weeks of the pack** (6 Jul – 30 Aug 2026) were held out of writing rules v1.0 and replayed as the pilot period (v1.1 also used the 400 labeled pilot v1 records from it, never the fresh v2 records): 6,206 reviews and 1,030 chats, about 731,560 real records at the export rates. Users, usage and money are not in the pack. |
| Daily Store and Support exports | One import of the pack ZIP. Each file's checksum, last record, import time and **declared coverage window** (from the pack README: reviews Sep 2023 – Aug 2026, chats Sep 2025 – Aug 2026) are recorded on the *Data & evaluation* page. A real export would declare its own window. |
| A late or missing export | The *Simulate a late Support export* button. |
| Scheduled Monday publication | The weekly editions are built on start-up. Revised editions come from the *Publish* button. Arrival lag, freshness and the Monday deadline are therefore not measured. |
| Notification of Product Ops on a hold | Not built. The hold banner states the action required and says that no notification is sent. |
| Encrypted backup storage, 12-month retention | Not built. Derived data is rebuilt from versioned inputs in seconds, but corrections and decisions live only in `var/`; restore from backup is untested. |
| Lead decisions and analyst corrections | Entered in the UI during the demo. None ship with the repository. |

## How the numbers are computed

- **Unit:** one store review or one support chat. Counts are messages, not people: the pack has no user IDs.
- **Sample:** each week, up to 400 records per source, chosen by a fixed seed. Chats never reach 400 (73–154 a
  week in the pack), and reviews fall short in the 18 weeks of Sep–Dec 2025 (135–340, when the export kept 1 in
  30). Then every record is used and the page flags *small sample*. The ±5-point claim holds only for a full 400.
- **Share:** records with the topic ÷ all sampled records of that source. Empty and off-topic records stay in
  the denominator, and shares can sum above 100%.
- **Uncertainty:** each share shows a 95% Wilson interval.
- **Volume estimates:** they scale by the pack's export rates (reviews 1/30 before 2026 and 1/10 after; chats
  1/650) and are always shown next to the raw counts.
- **Support's own categories:** full daily counts that cannot be opened to quotes. They are shown as context,
  separately.
- **Releases:** they join on the app version the customer reported. Web chats have no version and stay in an
  *unknown* bucket. A release is context for an investigation, not proof of cause.
- **Freeze:** each weekly edition freezes its members with their text, statuses and partial evidence, the
  assignments with their matched spans, counts, versions, feed checksums and cutoff, in one transaction. Later
  imports, rule changes and rebuilds cannot alter it. It is published only when all checks pass:
  1. each feed **declares coverage through the end of the week** (a volume comparison with the trailing 8-week
     median is kept as a second, anomaly check; with no 8-week history, coverage alone decides);
  2. the release calendar is fresh;
  3. every count equals the number of quotes it links to, and the sample composition adds up to the denominator;
  4. otherwise the edition is **held**, and the last verified edition stays on screen.
- **Composition:** every sampled record is either in a priority topic or in exactly one residual category (empty,
  no issue, vague, partial evidence, other issue, or *topic removed by an analyst*).
- **Accuracy chips:** each share carries the result of the locked test of the rules that froze it.
- **Import repairs:** the importer quarantines 78 reviews that have no timestamp and drops 178 duplicate rows. It
  also repairs 215 `DD.MM.YYYY` dates, which fill exactly the 4–12 Nov 2024 gap, plus store, rating and version
  formats and HTML entities. Every repair is listed on the record.

## Repository map

```
run.py                      the one command
nimbus/
  ingest.py                 read the ZIP, validate, repair or quarantine, dedupe, join releases
  classify.py, taxonomy.json  explicit rules (v1.1.0) with rule IDs, matched spans, typo repair, partial evidence
  real_words.txt            dictionary that stops typo repair from changing real words (built from dev data)
  digest.py                 weekly sample, shares, intervals, snapshot freeze, publication checks, audit draw
  web.py, charts.py, static/  local web interface and inline SVG charts
  tfidf.py, models/         TF-IDF candidate: stdlib inference and its exported artifact
  gigachat.py               GigaChat candidate: request contract, answer validator, API client, cache, offline replay
  classifiers.py            picks the classifier (rules, or the tfidf or gigachat candidate)
  build.py                  staged rebuild that keeps frozen editions, corrections and decisions
  db.py, config.py
evaluation/
  codebook.md               labeling instructions v1.2 (codebook_v1.1.md labeled the fresh test v2,
                            codebook_v1.0.md test v1)
  make_splits.py            froze the v1 test and pilot samples before any rule was written
  make_fresh_test.py        drew the fresh v2 test from the untouched part of the pilot period
  data/                     split manifests, labeling sheets, all readers' labels, spot-check sheets
  evaluate.py               scores a set into an immutable run record and composes the report
  compare_candidates.py     rules v1.0 / v1.1 / TF-IDF / hybrid on grouped development folds
  known_failures.py         groups every error by cause (fresh test, then v1 history)
  bench.py, scorecard.py    operating measurements; acceptance scorecard
  templates.py              template groups (exact and close variants) for grouped splits
  reserve_final.py          reserved the untouched final sample with its sampling plan
  freeze_reserve.py         froze it with a lock and per-record template flags (new vs seen wording)
  dev_base.py               the frozen development base: IDs, template groups, folds, hashes
  dev_labels.py             development labels reconciled to codebook v1.2, plus the enriched set
  train_tfidf.py            TF-IDF comparison on grouped folds; artifact and parity fixture export
  candidate_run.py          candidate vs rules on all weeks: shares, changed records, audit load
  gigachat_trial.py         GigaChat development trial: probe, run, offline report, freeze, demo cache
  results/                  results.md/json, runs/, locks/, errors_*.csv, known_failures.md, candidates.md,
                            ops_measurements.md, scorecard.md, scoring_log.md
tests/                      rule regression tests, import/digest/web integration tests, integrity and
                            evaluation-provenance tests from the acceptance audit
materials/                  the case, brief, report, pitch, architecture board, HW6 brief and data pack
IMPLEMENTATION_PLAN.md      the plan this prototype follows
PROTOTYPE_AUDIT.md          the acceptance audit of the first prototype; AUDIT_RESPONSE.md maps each finding
                            to its change and its check
TFIDF_CLASSIFIER_PROPOSAL.md  the second audit's proposal; TFIDF_RESPONSE.md maps each step to its output
CODEBOOK_V1_2_DECISION.md   the team's ratification of codebook v1.2 and the GigaChat plan (English translation
                            of CODEBOOK_V1_2_DECISION_RU.md, the original); CODEBOOK_V1_2_RESPONSE.md maps each
                            step to its output (Russian version: CODEBOOK_V1_2_RESPONSE_RU.md)
```

**Where this build departs from the plan:**
- It uses only Python's standard library instead of Flask, so it runs on a clean machine without installing
  anything.
- The v1 test set was drawn from Jan–Jul 2026, when the three incidents were active, so each topic has positives.
  The fresh v2 test had to come from the pilot period, the only untouched data left; some cells there have fewer
  than 20 positives and are reported as insufficient evidence.
- The gate is applied per topic and per source, as on the architecture board. The first prototype pooled the four
  topics per source; that is withdrawn.
- Rules v1.1 were written after reading the v1 errors, which the plan allows only with a fresh test afterwards;
  that fresh test is v2.
- There is no `run.ps1` launcher: with nothing to install, `py run.py` is the Windows command.

## Limitations

- **Synthetic, template-built texts.** 160 of the 771 non-empty fresh-test texts (176 of 770 in test v1) also
  occur word for word in data read during development, while the records themselves are disjoint. Real feedback
  will be more varied, and recall will drop.
- **Rules miss paraphrases and irony.** That is the expected weakness of the rules-first design, and the fresh
  test confirms it for stuck payments and rules-change complaints in chats. The audit queue is the safety net. On
  the same development records, a TF-IDF model passes 6 of 8 cells and GigaChat 1 of 8 (it over-calls stuck
  payments), so neither replaces the rules yet; the next step is new labels from a new export, not another model
  on the same records.
- **Thin positives.** Several cells have 4–16 positives even with 400 records per source; a pass there would need
  a larger or deliberately enriched labeled sample, reported separately from representative estimates.
- **Reference labels come from model readers.** The spot-check was a second model reading (Codex), not a human one.
- **No usage, conversion or cost data is in the pack.** Adoption and money figures belong to the pilot design,
  not to this repository.
