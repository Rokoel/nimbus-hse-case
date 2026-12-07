# Known failures, grouped by cause

Errors of rules v1.0.0 on the frozen test set (24: 23 missed, 1 wrong) and on the pilot sample (9). Causes were assigned after the single scoring run; no rule was changed afterwards, so the numbers in `results.md` stay the claim. Fixes below are designed for v1.1 and need a fresh, untouched labeled sample before any new accuracy claim.

**What happens to a failure in the product.** 27 of the 33 error records fell into a weekly digest sample; 18 of those were put in that week's analyst audit queue automatically (partial-evidence records always are; the rest by the random strata). The analyst opens the record, adds or removes the topic with a reason, and Product Ops publishes a revised edition; the automatic prediction is kept for evaluation. Errors outside the audit draw stay in the digest until a lead or analyst spots them on the quote page.

| Cause | Test | Pilot | What was done |
|---|---|---|---|
| P1 · Phrase gap: customer asks for confirmation that a payment went through | 4 | 3 | v1.1 candidate rule `confirmation that my payment ... went through`, with the counterexample 'Where can I download a receipt for my payment?' |
| P2 · Phrase gap: the biller did not receive the payment / it took days to arrive | 4 | 1 | v1.1 candidate rule for 'did not receive my payment' and 'payment to X took N days to arrive'; counterexample: 'transfer to a bank account takes 2 days' (Transfers). |
| P3 · Codebook boundary: a failed payment while the money is held | 3 | 3 | Codebook v1.1: 'money held after a failed payment' = payment_stuck; then a matching rule. Needs two human reviewers to settle before it changes a count. |
| P4 · Paraphrase outside the phrase list | 5 | 0 | Logged with examples. This is the recurring-language-variation signal the plan names as the trigger to compare a learned classifier (local TF-IDF with abstention) on the same partitions. |
| P5 · Sarcasm or irony without a topic word | 2 | 0 | Left to the analyst audit; rules do not try to read irony. |
| B1 · Rule bug: negation check looked across a sentence boundary | 1 | 0 | Fix designed for v1.1: limit the negation window to the matched sentence; regression test added as an expected failure until v1.1 ships. |
| B2 · Rule bug: an exclusion was too broad | 1 | 0 | Fix designed for v1.1: exclude only 'search ... biller' / 'list of billers' phrasing. |
| C1 · Codebook boundary: a cashback question followed by a complaint | 2 | 0 | Codebook v1.1 clarification; human adjudication. |
| C2 · Labeler judgement: one complaint read as one topic, rules gave two | 1 | 0 | Kept as is: both readings are defensible; logged for the codebook review. |
| C3 · Labeler inconsistency between stand-ins | 1 | 0 | Counted against the rules as labeled. This is why the README asks a teammate to spot-check labels. |
| C4 · Codebook silent | 0 | 2 | Codebook v1.1 decision needed (both relate to the Home redesign). |
| **Total** | **24** | **9** | |

## P1 · Phrase gap: customer asks for confirmation that a payment went through

The codebook counts a payment whose status stayed unclear; the rules only knew 'restart the app to see if my payment went through'. Partial evidence was detected, so these records are routed to the analyst audit queue.

**Action:** v1.1 candidate rule `confirmation that my payment ... went through`, with the counterexample 'Where can I download a receipt for my payment?'

- `ch942bb02` · test · chat · FN payment_stuck · app said: near_miss · audit queue 2026-01-12 (near-miss)  
  “Hi, I need a confirmation that my payment to CityPark parking went through. It was $16 to CityPark parking. Almost missed the due date because of this. Reference PM-849177, 16 January.”
- `chc89d810` · test · chat · FN payment_stuck · app said: near_miss · audit queue 2026-03-23 (near-miss)  
  “Well, hey. I need a confirmation that my payment to my landline went through. Waiting for your reply.”
- `ch48903b6` · test · chat · FN payment_stuck · app said: near_miss · audit queue 2026-03-16 (near-miss)  
  “Good afternoon. I need a confirmation that my payment to my landline went through. Besides, I can't find my saved billers on the new home screen.”
- `chce4ddee` · test · chat · FN payment_stuck · app said: near_miss · audit queue 2026-02-09 (near-miss)  
  “Hey. I need a confirmation that my payment to my landline went through. Reference PM-613484. Do I need to go to the office for this? Waiting for your reply!!!!!!”
- `ch8764025` · pilot · chat · FN payment_stuck · app said: near_miss · audit queue 2026-07-13 (near-miss)  
  “Look, hi team, I need a confirmation that my payment to Pedalo bike rental went through. When will it be fixed? Just saying.”
- `chd137ee0` · pilot · chat · FN payment_stuck · app said: near_miss · audit queue 2026-07-06 (near-miss)  
  “Hello, I need help. I need a confirmation that my payment to the school lunch account went through.”
- `ch499c716` · pilot · chat · FN payment_stuck · app said: near_miss · audit queue 2026-08-03 (near-miss)  
  “Listen, hey. I need a confirmation that my payment to Pedalo bike rental went through. $16.28 of my money is gone. Please check. Come on.”

## P2 · Phrase gap: the biller did not receive the payment / it took days to arrive

Delivery-side wording ('they did not receive my payment', 'took 8 days to arrive') has no stall verb.

**Action:** v1.1 candidate rule for 'did not receive my payment' and 'payment to X took N days to arrive'; counterexample: 'transfer to a bank account takes 2 days' (Transfers).

- `rvddaa5a2` · test · review · FN payment_stuck · app said: other_issue · not in a weekly digest sample  
  “UPDATE: PAYMENT TO BRIGHTSIDE INSURANCE TOOK 3 DAYS TO ARRIVE, GOT A LATE FEE. IT WAS $24.32 TO CITYPARK PARKING. I AM OUT $24.32 AND NOBODY CAN SAY WHEN IT COMES BACK. UNUSABLE. HOPE SOMEONE READS THIS.”
- `ch894e5b2` · test · chat · FN payment_stuck · app said: other_issue · in a digest sample, not in the audit draw  
  “Honestly, hi, the kindergarten fee says they did not receive my payment of $145.71 made on 26 February. I am out $145.71 and nobody can say when it comes back.”
- `rvd81ecf8` · test · review · FN payment_stuck · app said: cashback_rules · in a digest sample, not in the audit draw  
  “First you cut the cashback, now this. Payment to my landline took 8 days to arrive, got a late fee. Will change the rating when it works. App version 5.28.0.”
- `ch2629486` · test · chat · FN payment_stuck · app said: other_issue · in a digest sample, not in the audit draw  
  “Hello, CityPark parking says they did not receive my payment of $50.43 made on 16 January. Reference PM-118870.”
- `rvdd7dc3c` · pilot · review · FN payment_stuck · app said: near_miss · not in a weekly digest sample  
  “used to love this app started right after the new home screen arrived paid citypark parking they say they got nothing reference pm-254288 15 july around 13:20”

## P3 · Codebook boundary: a failed payment while the money is held

Codebook v1.0 says a failed payment without a pending state is other_issue, but also that money taken while the payment shows pending counts. The stand-in labelers read 'money is still held' as pending; the rules followed the exclusion.

**Action:** Codebook v1.1: 'money held after a failed payment' = payment_stuck; then a matching rule. Needs two human reviewers to settle before it changes a count.

- `ch1d0793b` · test · chat · FN payment_stuck · app said: cashback_missing · audit queue 2026-01-19 (random: has topic)  
  “URGENT. I did not get cashback for a purchase of $17 in groceries. Also, when will $17 come back? The payment to Lumen Internet failed on 19 January and the money is still held.”
- `ch8e7a09f` · test · chat · FN payment_stuck · app said: near_miss · audit queue 2026-01-19 (near-miss)  
  “Hi, when will $36 come back? The payment to the school lunch account failed on 22 January and the money is still held. On top of that, I do not remember my PIN and the recovery link does not come. It went through in t...”
- `ch7bab99d` · test · chat · FN payment_stuck · app said: near_miss · audit queue 2026-03-23 (near-miss)  
  “Hello, I need help. The fuel payment failed at the pump but $21.22 was held. Please help.”
- `ch2f080df` · pilot · chat · FN payment_stuck · app said: near_miss · audit queue 2026-07-20 (near-miss)  
  “hello the fuel pyament failed at the pump but $34 was held waiting for your reply”
- `ch5b18a33` · pilot · chat · FN payment_stuck · app said: near_miss · audit queue 2026-08-10 (near-miss)  
  “Good morning. The fuel payment failed at the pump but $58.30 was held. Waiting for your reply.”
- `ch66ebcf8` · pilot · chat · FN payment_stuck · app said: near_miss · audit queue 2026-07-13 (near-miss)  
  “Look, URGENT. The fuel payment failed at the pump but $21.99 was held. Also, online payment with the virtual card fails. Left without paying. Please check. 👎”

## P4 · Paraphrase outside the phrase list

Wording not seen in development data ('kill the app three times', 'money was taken but the payment never went through', 'the spinner kept spinning after I confirmed', 'offer said 10% back, got nothing', 'where can I find parking').

**Action:** Logged with examples. This is the recurring-language-variation signal the plan names as the trigger to compare a learned classifier (local TF-IDF with abstention) on the same partitions.

- `chd1c8856` · test · chat · FN payment_stuck · app said: no_issue · in a digest sample, not in the audit draw  
  “Good evening. The spinner kept spinning after I confirmed $78.55 to AquaNet Water and now the balance is lower but there is no receipt.”
- `rv8aab7c0` · test · review · FN payment_stuck · app said: near_miss · audit queue 2026-01-19 (near-miss)  
  “Money was taken but the payment never went through. Left without paying. Fix it. Customer since 2024. Version 5.16.0, Orchard 14.”
- `rv5b8a926` · test · review · FN cashback_missing · app said: other_issue · audit queue 2026-05-25 (random: no topic)  
  “OFFER SAID 10% BACK, GOT NOTHING. IT IS SEVERAL DOLLARS A MONTH, BUT IT IS MY MONEY. DELETING THIS GARBAGE.”
- `rv6307f06` · test · review · FN payment_stuck · app said: near_miss · audit queue 2026-02-02 (near-miss)  
  “One star. Payments take forever since the latest update. Had to kill the app three times to see if my payment went through. Noticed it on 22 January.”
- `ch8579916` · test · chat · FN home_navigation · app said: no_issue · in a digest sample, not in the audit draw  
  “Hey. Where can I find parking after the update?”

## P5 · Sarcasm or irony without a topic word

'Great update, now paying a bill is a treasure hunt', 'Nimbus Plus. Plus for whom?'

**Action:** Left to the analyst audit; rules do not try to read irony.

- `rvadd65b2` · test · review · FN cashback_rules · app said: no_issue · not in a weekly digest sample  
  “Nimbus Plus. Plus for whom? Fix it. With Nimbus since 2023.”
- `rvdbebfc9` · test · review · FN home_navigation · app said: no_issue · in a digest sample, not in the audit draw  
  “Great update, now paying a bill is a treasure hunt. Moving to Zephyr.”

## B1 · Rule bug: negation check looked across a sentence boundary

'not happy. payment stuck as pending...' - the 'not' of the previous sentence cancelled the match.

**Action:** Fix designed for v1.1: limit the negation window to the matched sentence; regression test added as an expected failure until v1.1 ships.

- `rv19119d8` · test · review · FN payment_stuck · app said: other_issue · not in a weekly digest sample  
  “not happy. payment stuck as pending over the weekend. $30 of my money is gone. 28 june, around 16:10.”

## B2 · Rule bug: an exclusion was too broad

HN1 excludes sentences with 'biller' to keep search-quality complaints out, which also dropped 'I can't find my saved billers on the new home screen'.

**Action:** Fix designed for v1.1: exclude only 'search ... biller' / 'list of billers' phrasing.

- `ch48903b6` · test · chat · FN home_navigation · app said: near_miss · audit queue 2026-03-16 (near-miss)  
  “Good afternoon. I need a confirmation that my payment to my landline went through. Besides, I can't find my saved billers on the new home screen.”

## C1 · Codebook boundary: a cashback question followed by a complaint

'When is pending cashback paid out? ... $135 less than I was promised' - the codebook calls the question no_issue but the labeler read the second sentence as a complaint.

**Action:** Codebook v1.1 clarification; human adjudication.

- `ch077dfa0` · test · chat · FN cashback_missing · app said: other_issue · in a digest sample, not in the audit draw  
  “Hello, I need help. When is pending cashback paid out? Not the end of the world, but not what was promised. Thanks in advance.”
- `ch88c8c89` · test · chat · FN cashback_missing · app said: other_issue · in a digest sample, not in the audit draw  
  “Hi team, when is pending cashback paid out? That is $135.33 less than I was promised! Do I need to go to the office for this? Waiting for your reply!”

## C2 · Labeler judgement: one complaint read as one topic, rules gave two

'cashback ... not credited, only $2 came' next to 'I want the old conditions back': the labeler judged it a rules complaint only.

**Action:** Kept as is: both readings are defensible; logged for the codebook review.

- `ch79d1de1` · test · chat · FP cashback_missing · app said: cashback_missing;cashback_rules · audit queue 2026-05-11 (random: has topic)  
  “I want the old cashback conditions back or I close my account. The cashback for my groceries purchases was not credited, only $2 came.”

## C3 · Labeler inconsistency between stand-ins

'parking session did not start ... it went through in the end' was other_issue for one stand-in and payment_stuck for another on the same pattern.

**Action:** Counted against the rules as labeled. This is why the README asks a teammate to spot-check labels.

- `ch259963d` · test · chat · FN payment_stuck · app said: other_issue · in a digest sample, not in the audit draw  
  “good afternoon my parking session did not start and i got a fine it went through in the end after 18 nervous minutes what should i do?”

## C4 · Codebook silent

'Icons all look the same now' and 'Where did my recent searches go?' are not settled by v1.0.

**Action:** Codebook v1.1 decision needed (both relate to the Home redesign).

- `rv2f2724c` · pilot · review · FN home_navigation · app said: no_issue · not in a weekly digest sample  
  “Icons all look the same now. So many banners and stories, I just want my payments. Irritating, but I can live with it. Four stars until it is fixed.”
- `rv468f433` · pilot · review · FP home_navigation · app said: home_navigation · not in a weekly digest sample  
  “Where did my recent searches go? Irritating, but I can live with it.”
