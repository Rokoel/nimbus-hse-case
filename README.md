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
| `python run.py --rebuild` | rebuild the database from the pack (keeps decisions and corrections) |
| `python -m unittest discover -s tests` | run the 28 tests (2 are known failures, marked as expected) |
| `python evaluation/evaluate.py --pilot-only` | recompute the pilot results (the test set was scored once; see below) |
| `python evaluation/bench.py` | rerun the operating measurements |

The generated database lives in `var/` and is not part of the repository.

## Demo: the three cases we show

These are the exact inputs we rehearse. The demo video uses the same run.

**1 · Typical: a Payments lead checks stuck payments.** Open *Weekly digest* and pick week **2026-01-19**,
the week after release R-17. *Payment stuck or not completed* is **5.8% of store reviews (23 of 400)** and
**10.9% of support chats (13 of 119)**. Click the share to see the 23 quotes, each with its matched words
highlighted, the rule that matched, the app version and the release. The chart shows that chats peaked that week
and reviews peaked a week later (9.5% in week 2026-01-26), as the Head of Support said. By the latest week
(2026-08-24) the share is back to 0.8% of reviews, below the Sep–Dec 2025 level of 1.2%: *the data supports the
Payments lead's view that it is no longer them*. Record *investigate* with a reason. It appears in the *Decision
log*. On the same page, *Can't find features on Home* tells the opposite story: 0.35% of reviews in Sep–Dec 2025,
17.0% in week 2026-03-16 right after the redesign (R-21), and still 5.4% in Jul–Aug 2026.

**2 · Hard: one chat with two problems and a misleading tag.** Search **`ch9993c8b`**: *"payment is stuck in
processing, can you push it through? On top of that, my card is blocked…"*. The Support agent closed it as
*Account access / Blocked account or card*. The digest still counts it as a stuck payment, and the evidence
shows rule PS1 and the matched span. The blocked card stays visible as the agent's tag. Other hard inputs the
rules handle: typos ("casback", "paymnet"), `DD.MM.YYYY` dates, HTML entities, and "pending" that belongs to
verification, a transfer or cashback rather than a payment (`chc5da17b`).

**3 · Failure, and what happens next.** Rules v1.0 miss **`rv8aab7c0`**: *"Money was taken but the payment never
went through."* It has no stall word, so the rule does not fire. Because it names a payment problem, the record
is marked *partial evidence* and placed in the week's **Audit queue** (week 2026-01-19, stratum *near-miss*).
The analyst opens it, adds *Payment stuck* with a reason, and presses **Publish revised edition** on the digest
page. Edition 2 counts 24 of 400, and the automatic label is kept unchanged for evaluation. A pipeline failure
works the same way: **Simulate a late Support export** creates an edition whose chat feed check fails. That
edition is **held**, and the page shows the last verified edition with the reason.

## Results on the frozen test set and the pilot

Metric (from the specification and the architecture board): **precision = TP/(TP+FP) and recall = TP/(TP+FN)**,
counted per (record, topic) for the four priority topics. Threshold: **precision ≥ 90% and recall ≥ 80%** per
source. The test set was **scored once**, with rules locked
(`evaluation/results/scoring_log.md`, `test_scored.lock`).

| Set | Source | Records | Positives | Precision | Recall | Meets threshold |
|---|---|---|---|---|---|---|
| Frozen test (Jan 5 – Jul 5 2026) | Store reviews | 400 | 52 | 100.0% (44/44) | 84.6% (44/52) | yes |
| Frozen test | Support chats | 400 | 50 | 97.2% (35/36) | 70.0% (35/50) | **no**: recall |
| Frozen test | Both | 800 | 102 | 98.8% (79/80) | 77.5% (79/102) | **no**: recall |
| Pilot (Jul 6 – Aug 30 2026) | Store reviews | 200 | 32 | 96.8% (30/31) | 93.8% (30/32) | yes |
| Pilot | Support chats | 200 | 26 | 100.0% (20/20) | 76.9% (20/26) | **no**: recall |
| Pilot | Both | 400 | 58 | 98.0% (50/51) | 86.2% (50/58) | yes |

Per-topic rows, 95% intervals and every error are in [`evaluation/results/results.md`](evaluation/results/results.md)
and `errors_test.csv`. Most misses are **stuck payments described in words the rules do not know**, mostly in
chats. The errors are grouped by cause, with examples and what was done, in
[`evaluation/results/known_failures.md`](evaluation/results/known_failures.md). That file covers 2 rule bugs,
3 phrase gaps, 4 codebook boundaries and labeler inconsistency. The pilot scores higher than the test set mainly
because stuck payments, the weakest topic, had faded by the pilot period. Rules stay at v1.0.0 so these numbers
stay valid. The fixes are designed for v1.1 and need a fresh labeled sample before anyone claims a new number.

Operating measurements on a laptop ([`ops_measurements.md`](evaluation/results/ops_measurements.md)):
- **Pages:** with 12 leads opening pages at once, p95 was 274 ms (target ≤ 2 s).
- **Import:** a full replay of the pack (import, validation, classification and 52 weekly snapshots) ran far
  above the 1,450 and 4,350 records/hour targets.

## Versions and stand-ins

| What | Version |
|---|---|
| Rules ("the model") | `nimbus/taxonomy.json` **v1.0.0** with `classify.py`, `ingest.py` and `real_words.txt`: code+rules SHA-256 prefix **`aaf1e5ae73c9647f`** (in `results.json`) |
| Codebook | `evaluation/codebook.md` v1.0 |
| Data | Nimbus data pack v1, `materials/case-06-nimbus-data.zip`, SHA-256 `c1ae5e5c6b57…` (full value in `evaluation/data/splits.json`) |
| Split | seed `nimbus-split-v1`, record IDs in `evaluation/data/splits.json` |
| Runtime | Python standard library only; tested from a clean copy on Python 3.9.6, 3.12 and 3.14 (macOS) |

The prototype stands in for parts of a real pilot. Each stand-in is listed here.

| Real thing | Stand-in in this repository |
|---|---|
| Two independent human reviewers with adjudication | **Claude stand-in labelers.** Three separate Claude agents labeled the test set (A, B) and the pilot sample (C). Each saw only `evaluation/codebook.md` and the texts: no rules, ratings, Support tags, dates or predictions. Labels are in `evaluation/data/labels/`. Their hand-back notes named a few test records. No topic rule was changed after the first note arrived. A **human spot-check of 50 labels** is prepared in `evaluation/data/labels/spotcheck_50.csv` (score it with `python evaluation/spotcheck.py score`). Until a teammate fills it in, the labels are provisional. |
| A live pilot with Nimbus users | The **last 8 complete weeks of the pack** (6 Jul – 30 Aug 2026) were held out of all rule writing and replayed as the pilot period: 6,206 reviews and 1,030 chats, about 731,560 real records at the export rates. Users, usage and money are not in the pack. |
| Daily Store and Support exports | One import of the pack ZIP. Its checksums and cutoffs are recorded on the *Data & evaluation* page. |
| A late or missing export | The *Simulate a late Support export* button. |
| Scheduled Monday publication | The weekly editions are built on start-up. Revised editions come from the *Publish* button. |
| Encrypted backup storage | Not built. The database is rebuilt from versioned inputs in seconds. |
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
- **Freeze:** each weekly edition freezes its member IDs, assignments, counts, versions and cutoff in one
  transaction. It is published only when four checks pass:
  1. both feeds are complete against their trailing 8-week median;
  2. the release calendar is fresh;
  3. every count equals the number of quotes it links to;
  4. otherwise it is **held**.
- **Import repairs:** the importer quarantines 78 reviews that have no timestamp and drops 178 duplicate rows. It
  also repairs 215 `DD.MM.YYYY` dates, which fill exactly the 4–12 Nov 2024 gap, plus store, rating and version
  formats and HTML entities. Every repair is listed on the record.

## Repository map

```
run.py                      the one command
nimbus/
  ingest.py                 read the ZIP, validate, repair or quarantine, dedupe, join releases
  classify.py, taxonomy.json  explicit rules with rule IDs, matched spans and typo repair
  real_words.txt            dictionary that stops typo repair from changing real words (built from dev data)
  digest.py                 weekly sample, shares, intervals, snapshot freeze, publication checks, audit draw
  web.py, charts.py, static/  local web interface and inline SVG charts
  build.py, db.py, config.py
evaluation/
  codebook.md               labeling instructions
  make_splits.py            froze the test and pilot samples before any rule was written
  data/                     split manifest, labeling sheets, stand-in labels, spot-check sheet
  evaluate.py               scores the test set (once) and the pilot
  known_failures.py         groups every error by cause
  bench.py                  operating measurements
  results/                  results.md/json, errors_*.csv, known_failures.md, ops_measurements.md
tests/                      rule regression tests, import/digest/web integration tests
materials/                  the case, brief, report, pitch, architecture board, HW6 brief and data pack
IMPLEMENTATION_PLAN.md      the plan this prototype follows
```

**Where this build departs from the plan:**
- It uses only Python's standard library instead of Flask, so it runs on a clean machine without installing
  anything.
- The test set is drawn from Jan–Jul 2026, when the three incidents were active, so each topic has positives.
- The headline metric is pooled across the four topics, because the per-topic counts are small.

## Limitations

- **Synthetic, template-built texts.** 176 of the 770 non-empty test texts also occur word for word in
  development data, while the records themselves are disjoint. Real feedback will be more varied, and recall will
  drop.
- **Rules miss paraphrases and irony.** That is the expected weakness of the rules-first design. The audit queue
  is the safety net. If the misses keep coming, the plan's trigger to compare a local TF-IDF classifier with
  abstention applies.
- **Reference labels come from stand-ins** until the human spot-check is done.
- **No usage, conversion or cost data is in the pack.** Adoption and money figures belong to the pilot design,
  not to this repository.
