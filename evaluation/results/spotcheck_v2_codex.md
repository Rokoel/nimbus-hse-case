# Spot-check of the v2 reference labels by a second reader: Codex (model review)

Sheet `evaluation/data/labels/spotcheck_v2_codex.csv`, decision in `CODEBOOK_V1_2_DECISION_RU.md`. The reader saw the texts without the reference columns and applied codebook **v1.1**, the version test v2 was labeled and scored with. **This is a model reading, not a human one**: the reference labels stay model-made.

Identical topic sets: **56 of 68**. The sheet deliberately contains every record where the app and the reference disagree, so this rate does not carry over to the archive or to classifier accuracy.

| Stratum | Records | Same topics | Different |
|---|---:|---:|---:|
| agreed negative | 20 | 20 | 0 |
| app disagrees | 24 | 12 | 12 |
| agreed positive | 20 | 20 | 0 |
| adjudicated | 4 | 4 | 0 |

## Every difference

| Record | Source | Reference (v1.1) | Second reader (v1.1) | App (rules v1.1) | Dev label (v1.2) | Reader's reason |
|---|---|---|---|---|---|---|
| ch3f08a95 | chat | cashback_missing;cashback_rules | cashback_missing | cashback_missing | cashback_missing;cashback_rules | Explicit cashback shortfall. No named change in programme terms. |
| chf1cdfdb | chat | cashback_missing;cashback_rules | cashback_missing | cashback_missing | cashback_missing;cashback_rules | Expected fuel cashback absent. No specific change of terms stated. |
| ch239e911 | chat | home_navigation | no_issue | no_issue | no_issue | Routine request for a receipt; no missing feature described. Boundary in v1.1. |
| chf7e3ead | chat | payment_stuck | other_issue | other_issue | payment_stuck | Scanner fault; eventual completion does not explicitly identify a delayed payment. |
| chc552869 | chat | cashback_missing | no_issue | other_issue | no_issue | Timing question and general frustration without an explicit shortfall or delay. |
| chd861a6a | chat | cashback_missing | other_issue | other_issue | other_issue | White screen is concrete. Pending-cashback question gives no explicit shortfall. |
| cha4be3ce | chat | home_navigation | no_issue | no_issue | no_issue | Receipt-download question with no stated navigation failure. |
| chab2f0b3 | chat | cashback_missing | no_issue | other_issue | no_issue | Pending-cashback timing question plus unrelated dissatisfaction. |
| ch6c1128d | chat | payment_stuck | other_issue | other_issue | payment_stuck | Purchased ticket fails to open. Text does not say the payment failed. |
| ch89a5425 | chat | payment_stuck | other_issue | other_issue | payment_stuck | Purchased ticket does not open; unclear what eventually went through. |
| rv1890446 | review | payment_stuck | other_issue | no_issue | payment_stuck | Insurance price changed; delayed event is not explicitly identified as payment. |
| chb711239 | chat | cashback_missing | no_issue | other_issue | no_issue | Pending-cashback timing question; ownership of money gives no explicit shortfall. |

In 12 of 12 differences the second reader gives the app's topic set: each is a topic the reference has and the app missed. Under codebook v1.2 the development label already equals the second reader's set in 6 of 12. The development labels of the other 6 (ch3f08a95, chf1cdfdb, chf7e3ead, ch6c1128d, ch89a5425, rv1890446) still differ from this reading and stay as labeled: they are the boundary cases the decision lists for implementation (a ticket or scanner failure after a purchase versus a payment that did not complete, and a second cashback topic without its own evidence). A human reading settles them.

## Sensitivity: test v2 if these readings replaced the reference

Locked run `test_v2__0dfc7ee9484cfdb7__2026-12-07T21-36-24` is unchanged. Recomputed only to show how much the verdicts depend on the disputed labels.

| Cell | Locked: P / R (positives) | Verdict | With the second reader: P / R (positives) | Verdict |
|---|---|---|---|---|
| review/payment_stuck | 100% / 75% (12) | fail | 100% / 82% (11) | insufficient evidence |
| review/home_navigation | 100% / 100% (22) | pass | 100% / 100% (22) | pass |
| review/cashback_missing | 100% / 100% (4) | insufficient evidence | 100% / 100% (4) | insufficient evidence |
| review/cashback_rules | 100% / 91% (34) | pass | 100% / 91% (34) | pass |
| chat/payment_stuck | 100% / 70% (20) | fail | 100% / 82% (17) | insufficient evidence |
| chat/home_navigation | 100% / 88% (16) | insufficient evidence | 100% / 100% (14) | insufficient evidence |
| chat/cashback_missing | 100% / 83% (24) | pass | 100% / 100% (20) | pass |
| chat/cashback_rules | 100% / 45% (11) | fail | 100% / 56% (9) | fail |

The released verdict stays the locked one. A cell that changes here depends on labels a second model reader disputes; a human reading of these records decides them.
