# Response to the codebook v1.2 decision and the GigaChat plan

*English version of [`CODEBOOK_V1_2_RESPONSE_RU.md`](CODEBOOK_V1_2_RESPONSE_RU.md). The decision it answers is
[`CODEBOOK_V1_2_DECISION.md`](CODEBOOK_V1_2_DECISION.md) (Russian original:
[`CODEBOOK_V1_2_DECISION_RU.md`](CODEBOOK_V1_2_DECISION_RU.md)).*

[`CODEBOOK_V1_2_DECISION.md`](CODEBOOK_V1_2_DECISION.md) is carried out on branch `gigachat`. Steps 1 and 2
are closed. For steps 3 and 4 the contract, validator, cache, development trial, offline report and an offline
replay candidate in the app are built, and the trial was run on the whole development base. **GigaChat does not
qualify: it passes 1 of 8 development cells** (rules v1.1 pass 4, TF-IDF 6, on the same records). Under the decision
criterion the reserved sample stays unscored. The released classifier is still rules v1.1; their hash
`0dfc7ee9484cfdb7` has not changed.

## Codebook and spot-check

| Decision item | What was done | Where |
|---|---|---|
| Ratify v1.2 | In `codebook.md` only the status line changed: the revision of commit e0bfed6 is ratified, with a link to the decision. No labeling rule changed. | `evaluation/codebook.md` |
| 68-record spot-check | The summary was recomputed from the CSV and matches the decision: 56 of 68, all 12 disagreements in the group "the app and the reference labels disagreed". In all 12, Codex sees the same topic set as the app: these are topics the reference labels assigned and the app missed. The v1.2 labels already agree with Codex's reading in 6 of them (pending cashback, receipt). The other 6 stay open boundary cases: `ch3f08a95` and `chf1cdfdb` (a second cashback topic without separate evidence), and `chf7e3ead`, `ch6c1128d`, `ch89a5425`, `rv1890446` (a ticket or scanner fault versus an unfinished payment). A human reading decides them. | `evaluation/results/spotcheck_v2_codex.md`, `evaluation/spotcheck.py review` |
| Sensitivity of test v2 | The locked run does not change. If Codex's readings replaced the reference labels on those 12 records, reviews · payment_stuck and chats · payment_stuck would move from "fail" to "insufficient evidence" (recall 82%, but fewer than 20 positives), and chats · cashback_rules would stay "fail" (56%). The verdicts in these cells depend on disputed labels. | same |

The spot-check was done by a second model, not a human. The README and the scorecard still describe the labels as
model-made and provisional.

## Step 1 · A reproducible comparison base

* **One list.** `evaluation/data/dev_base_v1.2.json` fixes 2,587 development IDs with source, part
  (representative or enriched), stratum, template group and outer fold. It also holds the inner-fold rule and
  the hashes of the labels, the codebook and the reserve. `evaluation/dev_base.py` checks the hashes on every load.
  Rules, TF-IDF and GigaChat read this base. The TF-IDF comparison, rerun on the base, reproduced the earlier
  out-of-fold predictions byte for byte, so the result is unchanged: TF-IDF 6 of 8 cells, rules 4 of 8.
* **Per-source thresholds.** In the comparison, payment_stuck used separate thresholds for reviews and chats in
  every fold, because both sources have at least 20 positive groups. The export used one shared threshold. Model
  1.1.0 is exported by the same procedure: payment_stuck has two thresholds (reviews 0.60, chats 0.68), the other
  topics one. The digest passes each record's source to `classify`. A test checks that the threshold is split
  exactly when the comparison rule requires it.
* **Decision parameters.** The grid and threshold chosen in each fold for each candidate are in
  `evaluation/results/tfidf/manifest.json`. The rule for rules v1.1: partial evidence counts as unresolved, that
  is, as a FN.

## Step 2 · Isolating the reserve

* **The leak was real.** TF-IDF 1.0.0 scored 1,418 reserved texts while choosing its uncertainty band: they were
  in the digest's weekly samples. They had no labels then and have none now. In 1.1.0 the band is chosen without
  reserved IDs. The reserve sits in the pilot weeks (about a third of the sample), so each week's count is scaled
  to the full sample size by ID count, without scoring reserved texts. The band stayed at 0.5 × threshold (an
  estimate of up to 19.7 unresolved records a week against a capacity of 20; at most 15 in the 52-week run).
* **Freeze.** `evaluation/results/locks/final_reserve.lock` holds the hashes of the manifest and of the
  template-flag file and lists everything that has touched reserved texts so far.
* **New templates.** Every reserved ID has a flag in `evaluation/data/splits_final_templates.json`:

| | New template | Close variant of a read one | Exact template of a read one | Empty text |
|---|---:|---:|---:|---:|
| Reviews (1,970) | 437 | 672 | 754 | 107 |
| Chats (430) | 65 | 322 | 43 | 0 |

  The final check must be reported over all reserved records and separately over new templates. Chats have only
  65 new templates.
* **Checks.** `tests/test_reserve.py` checks that no reserved ID is in any label file, in the base or in the band
  sample. `tests/test_gigachat.py` checks the same for the prompt examples and for the demo-week cache, which never
  sends a reserved record. Weak topics are studied only on the development part.
* `candidate_run.py` and the candidate app classify every record of the archive, reserved ones included. That is
  a comparison of product behaviour, and nothing is tuned on it. The lock file says so.

## Step 3 · GigaChat on development data

`evaluation/gigachat_trial.py`. The design was declared in its docstring before the first call.

* **Records.** The frozen base: 1,927 non-empty representative records and 587 enriched ones. The folds are the
  rules' and TF-IDF's. Errors are compared on the same IDs.
* **Variants.** `minimal` is an instruction under v1.2, 5,802 characters: the four ratified boundaries, four hard
  boundaries and output rules (see "Model and prompt" below). `examples` adds labeled examples. For a record in
  outer fold f the examples come only from the other folds, one per slot: pending cashback with and without a
  shortfall, a payment returned late and an ordinary refund, a receipt question, both cashback topics, cashback lower
  because of the rules, a stuck payment in a review and a review payment problem that is not a hang. 9 of 10 slots
  are filled: "the receipt disappeared on the new Home" has no short example.
* **Report** (`report`, offline, from the cache). Eight "topic × source" rows with TP, FP, FN, precision, recall,
  positives and intervals. The enriched set is shown separately. Paired errors against rules v1.1 and TF-IDF (out of
  fold) on the same IDs. The share of invalid answers and API errors, and the positives missed because of them.
  Tokens, time, retries, and cost at a given price.
* **Choosing the variant.** More passing cells; on a tie fewer failed answers, then fewer tokens. `freeze` fixes the
  model, prompt, schema and parameters, and refuses to run until the representative set is fully answered.
* **Smoke subset** of 60 records: 5 positives per topic and source plus 10 with no topic. It checks the plumbing,
  price and latency, and gives no verdict.
* **Model.** On the smoke subset with the first prompt, the share of answers without a valid result was 28.8% for
  GigaChat-2, 20.3% for GigaChat-3-Lightning and 6.8% for GigaChat-2-Max (17, 12 and 4 of 59 texts; the smaller
  models returned empty answers and Russian phrases instead of topic IDs). GigaChat-2-Max was chosen (version
  2.0.30.01 in its answers), temperature 0.1, up to 512 tokens per answer.
* **Prompt revision before the full run.** After reading the smoke answers (60 development records) the prompt was
  revised once: four hard boundaries were added (cashback smaller than usual is cashback_rules only; "that is $X less
  than I was promised" adds no topic by itself; a declined or failed payment with no hang is other_issue, and a double
  charge is payment_stuck only if the first payment looked frozen; restarting the app to check a payment is
  payment_stuck, not home_navigation), output rules (topic IDs only, a residual status only in `residual`, each topic
  once, an exact quote) and the repair turn. These 60 records are part of the comparison base, so the revision is a
  small fit to development data; it is declared here. The prompt was not changed after the full run.

### Results ([`comparison.md`](evaluation/results/gigachat/comparison.md))

Both variants answered all 1,927 representative records. Precision / recall (positives); rules and TF-IDF from
[`decision.md`](evaluation/results/tfidf/decision.md):

| Cell | Rules v1.1 (optimistic) | TF-IDF (out of fold) | GigaChat `minimal` | GigaChat `examples` |
|---|---|---|---|---|
| Reviews · payment stuck (28) | 100% / 79% fail | 89% / 89% fail | 46% / 96% fail | 44% / 96% fail |
| Reviews · home navigation (60) | 100% / 95% pass | 91% / 85% pass | 86% / 95% fail | 79% / 95% fail |
| Reviews · missing cashback (14) | 100% / 100% insufficient | 86% / 86% fail | 82% / 100% fail | 56% / 100% fail |
| Reviews · cashback rules (61) | 100% / 95% pass | 96% / 85% pass | 95% / 92% pass | 97% / 93% pass |
| Chats · payment stuck (56) | 100% / 77% fail | 98% / 86% pass | 38% / 96% fail | 42% / 96% fail |
| Chats · home navigation (28) | 100% / 100% pass | 93% / 100% pass | 73% / 96% fail | 80% / 100% fail |
| Chats · missing cashback (42) | 95% / 98% pass | 95% / 95% pass | 82% / 100% fail | 89% / 100% fail |
| Chats · cashback rules (21) | 100% / 71% fail | 95% / 86% pass | 81% / 100% fail | 84% / 100% fail |
| **Cells passing** | **4 of 8** | **6 of 8** | **1 of 8** | **1 of 8** |

| | `minimal` | `examples` |
|---|---|---|
| Answers without a valid result after the repair turn | 5 of 1,940 (0.3%) | 10 of 1,940 (0.5%) |
| Answers that needed a retry | 113 | 97 |
| Tokens beyond the cached prompt (per record) | 159,667 (82) | 188,014 (97) |
| Time per record | 1.3 s | 1.2 s |

* **Choice.** Both variants pass 1 of 8 cells, so the declared rule decides on failed answers: `minimal`. It is
  frozen in `nimbus/models/gigachat.json` (GigaChat-2-Max, prompt `6496135a`, schema `b0e790fd`, repair turn
  `03472769`), status "candidate, not released: 1 of 8 development cells pass".
* **False stuck payments in reviews,** the error the decision singled out: 32 for `minimal` and 35 for `examples`,
  against 0 for the rules and 3 for TF-IDF. Over both sources `minimal` has 119; by the quoted words, 28 are ticket,
  scanner or parking faults, 23 transfers still processing, 12 double charges and 11 declined payments. Recall is
  high in every cell (92–100%): GigaChat finds the labeled topics, and over-calls payment problems.
* **The two cashback topics.** In 8 records `minimal` and the reference labels hold different cashback topic sets.
  The cashback cells fail on false positives (3 to 9 per cell), not on confusing one cashback topic for the other.
* **Decision.** The candidate does not pass the development check, so it is not scored on the reserve, and nothing
  is tuned further on these records. The reserved sample stays unscored for a future candidate.

## Step 4 · A separate candidate in the app

* `python run.py --classifier gigachat` works in its own database, `var/nimbus-gigachat.sqlite3`, and **never
  calls the API**. The classifier replays the validated answers of the frozen prompt from the cache.
* Every page of the candidate has a banner: the model name, "not released", and "offline replay from cache".
  The quality shown in the digest is the candidate's own development evaluation, labeled as not a locked test. The
  same is now done for TF-IDF.
* A GigaChat quote is stored as a span of the text and highlighted on the topic and record pages, with the
  candidate's version.
* A record without a valid answer has the status `model_error`. A week whose sample has such records is not
  published: the last verified edition stays, and the check lists the records.
* Switching between rules, TF-IDF and GigaChat keeps editions, quotes, corrections and decisions.
* Tests (`tests/test_gigachat.py`, 23 of them, no network): several topics in one message, empty text, a wrong
  quote, an unknown topic, a duplicate, a missing residual status, replay from cache, a changed prompt, refusal of
  a tampered prompt, the repair turn, a retry on 429, a token refresh on 401, a stop on 402, no retry on 400, a held
  week without answers and rollback, examples and demo-week answers never taken from the reserve.

## GigaChat contract

Implemented in `nimbus/gigachat.py`.

* **What the request carries.** Only the record's cleaned text, as the user message after the system prompt. The
  ID, rating, Support tag, dates and earlier classifier answers are not sent. The ID is joined to the answer
  locally. An empty text gets `empty` at once.
* **Structured answer.** Requested through `response_format` with a JSON schema and `strict`. The answer comes as
  a JSON string in `choices[0].message.content`. The documentation does not list the supported schema keywords, so
  before any archive text was sent, the `probe` command checked the schema on the synthetic example from the
  decision.
* **Validator.** Only the four topic IDs, no repeats. Every quote must be found in the text that was sent:
  exactly, or with different whitespace; case and words must match. An empty topic list needs one of `no_issue`,
  `other_issue` or `vague`. Up to 3 attempts. If an answer fails the check, the next attempt sends the model its
  own answer and the validator's reason (the `REPAIR` template, whose hash is stored in every cache entry). An
  empty answer or an API error repeats the original request. At temperature 0.1 a plain repeat almost always
  returned the same answer. After that the record is stored as `invalid` or `api_error` and counts as a FN in the
  metrics, not as a negative. A 402 stops the run.
* **Cache key.** Hashes of the text, codebook, schema and prompt, the model ID and the generation parameters. A
  cache entry stores the check result, quotes, tokens, time, attempts, the repair-template hash and the model
  version from the response. The report counts only answers of the current prompt, schema, template and codebook;
  earlier runs are listed on a separate line.
* **API.** `https://api.giga.chat/v1` with OAuth (`ngw.devices.sberbank.ru:9443`, scope from the environment). A
  User-Agent header is required. The key is read from `GIGACHAT_CREDENTIALS` or from a file outside the
  repository (`GIGACHAT_CREDENTIALS_FILE`) and never enters the repository. Both hosts are signed by the Ministry
  of Digital Development chain (Russian Trusted Sub CA → Russian Trusted Root CA); the root certificate is given
  through `GIGACHAT_CA_FILE`, and in a PEM file with several certificates each one starts on a new line. TLS
  verification is never turned off. Requests go one at a time: a personal key allows one concurrent stream.

## What is needed from the team

1. **A human reading** of the 6 open boundary records from the spot-check.
2. **New labels from a new export.** Two reserved chat cells cannot reach 20 positives in this pack, and review ·
   missing cashback has 14 development positives. A candidate that qualifies needs more labeled data, not another
   model on the same records.
3. **Rotating the GigaChat key** used for the trial. It is not stored in the repository; it was read from a file
   outside it.
4. **Demo of the candidate.** `cache-weeks 2026-01-19` fetched the frozen candidate's answers for the demo week:
   484 of its 485 non-empty sampled records got a valid answer. For `ch815fdf1` ("my cashback from the wniter
   campaign is missing") the model quoted "winter" three times, and the validator accepts only quotes found in the
   text. So `python run.py --classifier gigachat` holds that week as well, and its page names the record and the
   action; every other week is held because its answers were never fetched. Fetching more weeks sends their texts
   to the API and needs the team's approval; reserved records are never sent.
