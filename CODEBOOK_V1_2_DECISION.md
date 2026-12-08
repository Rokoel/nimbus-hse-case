# Nimbus · Ratification of codebook v1.2 and plan for the GigaChat experiment

*English translation of [`CODEBOOK_V1_2_DECISION_RU.md`](CODEBOOK_V1_2_DECISION_RU.md), the team's original; if the two differ, the Russian original holds.*

**Decision of 8 December 2026. Nimbus codebook v1.2 is ratified for further labeling and for comparing classifiers.** The ratified text is [the codebook revision from commit e0bfed6](https://github.com/Rokoel/nimbus-hse-case/blob/e0bfed69c18cffcdf0e4178b25d2fb28b346a1c4/evaluation/codebook.md). This document closes the wait for team ratification noted in that revision. Rules v1.1 remain the baseline classifier, and the local TF-IDF remains a candidate for comparison. The next experiment is GigaChat on the existing archive.

## Ratified topic boundaries

The labeler reads the customer's text. Each assigned topic needs its own evidence. One record can have several topics. If none applies, one residual status is chosen: `empty`, `no_issue`, `other_issue` or `vague`.

| Case | Decision under v1.2 |
|---|---|
| The customer asks when pending cashback will be paid out and threatens to close the account | Such a question on its own gets `no_issue`. `cashback_missing` needs information about an overdue payout or an underpayment. For example, the customer has already waited three weeks or received less than promised. |
| A payment came back only after a week | Assign `payment_stuck`, because the money for a specific payment was delayed. An ordinary refund of a purchase with no mention of a delay does not give this signal. |
| The customer asks where to download a receipt | Assign `no_issue` if this is an ordinary question about using the app. If the customer says that after a menu change the feature disappeared or became hard to reach, assign `home_navigation`. |
| The customer received less cashback and mentions a change to the program | `cashback_missing` requires evidence of under-crediting on a purchase, and `cashback_rules` requires evidence that the terms got worse. Assign both topics when the text supports each one separately. |

New decisions are recorded with the codebook version. Historical results are scored under the version that the corresponding reference labels were created with.

## Spot-check of 68 records

Codex read the texts in the worksheet without the reference-label columns, recorded topics and explanations, and then compared them with Claude's original labeling. This check applied **v1.1**, the version test v2 was scored under. Some boundary examples had already been discussed during the audit. This is an additional model reading. The attachment lists every decision with its author, including the disagreements. [Row-by-row CSV](evaluation/data/labels/spotcheck_v2_codex.csv)

| Selection group | Records | Topic set fully matched | Disagreements |
|---|---:|---:|---:|
| The app and the original reference labels disagreed | 24 | 12 | 12 |
| Agreed positive examples | 20 | 20 | 0 |
| Agreed negative examples | 20 | 20 | 0 |
| Examples previously reviewed by a third labeler | 4 | 4 | 0 |
| **Total** | **68** | **56** | **12** |

The full-match rate was **56/68 (82.4%)**. The sample deliberately includes all 24 disputed records, so this rate cannot be carried over to the whole archive or presented as classifier accuracy.

| Reason for the disagreement with the reference labels | Count | Example | Implication for the implementation |
|---|---:|---|---|
| A question about payout timing with no explicit delay or underpayment | 4 | `chc552869` | Check that the text actually reports a broken expectation. |
| An ordinary question about downloading a receipt | 2 | `ch239e911` | For the navigation topic, look for evidence that the customer lost the feature or has trouble finding it. |
| There is an underpayment, but a change to the program rules is not established | 2 | `ch3f08a95` | Support the second topic with a separate quote. |
| Unclear whether the payment itself was delayed | 4 | `ch6c1128d` | Distinguish a failure to access a purchased ticket, a faulty scanner and an incomplete payment. |

## Next development steps

1. **Lock in a reproducible comparison base.** For rules v1.1 and TF-IDF, store one list of development IDs, the text template groups, the label versions and the decision parameters. In the current comparison, TF-IDF has 6 passing cells out of 8, and the rules have 4 out of 8. When exporting TF-IDF, bring the per-source thresholds in line with the evaluation procedure, or recompute the base with a shared threshold policy. This makes it possible to compare GigaChat with the actual behavior of the working app. [Model comparison](evaluation/results/tfidf/comparison.md)
2. **Isolate the final reserve by ID.** The archive has 1,970 reviews and 430 chats reserved. For some of these texts, TF-IDF has already computed scores when the uncertainty band was chosen. Exclude all reserved IDs from GigaChat's examples, tuning and prompt selection. Freeze the manifest before the experiment, and report records with new text templates separately. Use the remaining development part of the archive to analyze weak topics.
3. **Test GigaChat on development data first.** Find a minimal instruction under v1.2 and compare it with a variant that contains boundary examples. For each held-out fold, examples are allowed only from its training part. Compare errors on the same IDs, above all the false stuck-payment label in reviews and the confusion between the two cashback topics. After the choice, lock one prompt version.
4. **Integrate the chosen variant as a separate candidate.** Connect it to the existing classifier interface, store its results in a separate database, and show the name of the active model and its own quality estimate. Keep quotes, decisions and earlier editions when the candidate is switched. Add tests for several topics in one message, empty text, a wrong quote and replay from the cache.

## GigaChat contract

Send the cleaned text of one record, in its original language. The record ID is linked to the result locally. Exclude the rating, the internal Support tag, the release date and earlier classifier outputs from the request. For empty text, return `empty` locally right away.

Example of the expected answer to "My bill payment is still pending. My cashback for groceries never arrived.":

```json
{
  "topics": [
    {"id": "payment_stuck", "quote": "My bill payment is still pending"},
    {"id": "cashback_missing", "quote": "My cashback for groceries never arrived"}
  ],
  "residual": null
}
```

- **API call.** Choose the model ID from the list of models available to the account. Read the key from the environment, and get the token via OAuth. The trial needs API access and permission to send the cleaned texts. Start with a small set of development records. [GigaChat API reference](https://developers.sber.ru/docs/ru/gigachat/api/reference/rest/gigachat-api)
- **Answer validation.** Use the structured output that the model supports. The validator checks that the IDs are allowed, that there are no duplicates, and that each quote is present in the text sent. An empty topic list requires one valid residual status. After a limited number of retries, store an invalid answer or an API error under a separate status. In the report, account for the share of such cases and the missed positives. [Structured responses](https://developers.sber.ru/docs/ru/gigachat/guides/structured-output)
- **Record-keeping and replay.** The cache key includes the hashes of the text, codebook, schema and prompt, the model ID and the generation parameters. Store the validation result, quotes, token usage, time and number of retries. For demonstrations, add a clearly labeled offline mode served from the cache. In the interface, show the quote the label was chosen on and the candidate version.

## Decision criterion

On the development set, present eight "topic × source" rows. For each row, give TP, FP, FN, precision, recall and the number of reference positive records. Next to them, show the paired errors against the rules and TF-IDF, the share of answers with an error, and the cost of the run. Use the enriched examples for diagnosis, and show them separately from the representative estimate.

If the candidate passes the development check, freeze the model, prompt, preprocessing and schema. Then score it once on the reserve from the **existing archive**. The acceptance target for each cell is **precision ≥ 90%, recall ≥ 80% and at least 20 positives**. If a threshold is missed, record the failure and the sample size. If the thresholds are met but there are fewer than 20 examples, the cell's outcome is **"insufficient data in the archive"**. Until that decision, GigaChat remains a candidate. Trials of the delivery schedule, rollout in teams and restore from backup are postponed under the decision on the current scope of work.
