# Known failures, grouped by cause

**What happens to a failure in the product.** A record with partial evidence for a topic goes to the week's audit queue automatically, also when another topic was found in the same message; random draws of assigned and unassigned records go there too. The analyst opens the record, adds or removes the topic with a reason, and Product Ops publishes a revised edition. Earlier editions and the automatic label are kept. Errors outside the audit draw stay in the digest until someone spots them on a quote page.

## Rules v1.1 on the fresh test v2

24 errors (24 missed, 0 wrong) in run `test_v2__0dfc7ee9484cfdb7__2026-12-07T21-36-24`. Causes were assigned after that single scoring; no rule was changed afterwards. The actions take into account codebook v1.2, ratified in `CODEBOOK_V1_2_DECISION_RU.md`, and the second-reader spot-check (`spotcheck_v2_codex.md`: a model reader, not a human). The locked run and its v1.1 labels are unchanged.

| Cause | Errors | What happens / what to do |
|---|---|---|
| V1 · Rules-change wording not in the phrase list | 9 | Rules candidates: 'usually around $X' comparison, 'nobody warned us', article-optional patterns (the pack drops articles systematically), 'cashback is a joke now', 'in the small print'. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. Spot-check: the second model reader read ch3f08a95 and chf1cdfdb as cashback_missing only, as the app did; their v1.2 development labels keep both cashback topics, so the two stay open for a human reading. It agreed with the reference on the other seven. |
| V2 · Pending-cashback question with general frustration | 4 | Settled by codebook v1.2 (ratified in CODEBOOK_V1_2_DECISION_RU.md): a pending-cashback question needs explicit evidence of a shortfall or delay, and frustration alone is not that. Under v1.2 none of the four is cashback_missing (development labels: three no_issue, one other_issue), as the app said; the second model reader agreed. The test stays scored under v1.1, the codebook its labels were made with. No rule is needed. |
| V3 · A payment returned after a week | 4 | Settled by codebook v1.2: a payment that came back only after days or weeks counts as payment_stuck, so the labels hold and these are misses of the rules; the second model reader agreed. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. |
| V4 · 'Went through in the end' after a named payment or purchase | 4 | Rules candidate: count the tail only when a payment, purchase, fuel, ticket or QuickPay word is in the same or the previous sentence; check precision on development data first. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. Spot-check: the second model reader read ch89a5425, chf7e3ead and rv1890446 as other_issue, as the app did; their v1.2 development labels keep payment_stuck, so the three stay open for a human reading. It agreed with the reference on rv2a43cef. |
| V5 · Money held for a purchase without a 'failed' word | 1 | Rules candidate: '$X of my money is held' after a purchase. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. Spot-check: the second model reader read ch6c1128d as other_issue, as the app did; its v1.2 development label keeps payment_stuck, so it stays open for a human reading. |
| V6 · Codebook boundary: 'Where can I download a receipt?' | 2 | Settled by codebook v1.2: a generic receipt-download question is a how-to request (no_issue), as the app said; the second model reader agreed. The test stays scored under v1.1, the codebook its labels were made with. Labels are not changed to fit predictions. |

### V1 · Rules-change wording not in the phrase list

Chats that compare this month's cashback with the usual amount ('it is usually around $25'), say 'nobody warned us', or drop the article the rules expect ('nobody told me about $10 cap'); reviews that say 'the cashback is a joke now' or 'changed the categories in the small print'. In most of these chats the missing-cashback complaint was found and only the rules complaint was missed.

**Action:** Rules candidates: 'usually around $X' comparison, 'nobody warned us', article-optional patterns (the pack drops articles systematically), 'cashback is a joke now', 'in the small print'. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. Spot-check: the second model reader read ch3f08a95 and chf1cdfdb as cashback_missing only, as the app did; their v1.2 development labels keep both cashback topics, so the two stay open for a human reading. It agreed with the reference on the other seven.

- `ch6b13d12` · chat · FN cashback_rules · app said: cashback_missing · audit queue 2026-07-06 (random: has topic)  
  “cashback for my groceries purchases was not credited, only $3.18 came. Also, login loop on my phone, already reinstalled. What else can I do? For June I got $3.18, year ago it was $17. That is $3.18 less than I was pr...”
- `chf1cdfdb` · chat · FN cashback_rules · app said: cashback_missing · audit queue 2026-07-20 (random: has topic)  
  “Hello, I need help. Why did I get no cashback for fuel this month? Nobody warned us. What should I do?”
- `ch3f08a95` · chat · FN cashback_rules · app said: cashback_missing · audit queue 2026-07-13 (random: has topic)  
  “URGENT. The cashback for my pharmacies purchases was not credited, only $2.94 came. Nobody warned us. What should I do?”
- `ch84c8312` · chat · FN cashback_rules · app said: cashback_missing · partial evidence: cashback_rules · audit queue 2026-07-06 (near-miss)  
  “Hello, cashback for my fuel purchases was not credited, only $6 came. Where can I see new cashback rules? Nobody told me about $10 cap. Also, I uploaded my ID 10 times already. Nobody warned us. Thanks in advance. ref...”
- `ch341379d` · chat · FN cashback_rules · app said: no_issue · audit queue 2026-07-13 (random: no topic)  
  “Hey. The transfer of $58.15 from 16 July is still processing. And another thing: my cashback for June is $4.84, it is usually around $21.40. Is this a mistake?”
- `che526a8d` · chat · FN cashback_rules · app said: cashback_missing · audit queue 2026-07-27 (random: has topic)  
  “Hey. My cashback for July is $3.87, it is usually around $25. Is this a mistake? The cashback for my pharmacies purchases was not credited, only $3.87 came. All I need is to make one payment.”
- `rv82bcd14` · review · FN cashback_rules · app said: no_issue · in a digest sample, not drawn for audit  
  “Well, paying used to take ten seconds, and the cashback is a joke now.”
- `rvb8ffcb2` · review · FN cashback_rules · app said: no_issue · audit queue 2026-07-27 (random: no topic)  
  “They changed the categories in the small print.”
- `rvfdbfd05` · review · FN cashback_rules · app said: other_issue · not in a weekly digest sample  
  “Really? Can't pay again, and the cashback is a joke now.”

### V2 · Pending-cashback question with general frustration

'When is pending cashback paid out? I am seriously thinking of closing the account.' Both readers counted these as complaints under codebook v1.1; the rule (CM6) only knew 'less than promised'.

**Action:** Settled by codebook v1.2 (ratified in CODEBOOK_V1_2_DECISION_RU.md): a pending-cashback question needs explicit evidence of a shortfall or delay, and frustration alone is not that. Under v1.2 none of the four is cashback_missing (development labels: three no_issue, one other_issue), as the app said; the second model reader agreed. The test stays scored under v1.1, the codebook its labels were made with. No rule is needed.

- `chc552869` · chat · FN cashback_missing · app said: other_issue · in a digest sample, not drawn for audit  
  “good morning when is pending cashback paid out? i am seriously thinking of closing the account please check”
- `chab2f0b3` · chat · FN cashback_missing · app said: other_issue · in a digest sample, not drawn for audit  
  “Good morning, when is pending cashback paid out? I am seriously thinking of closing the account. Waiting for your reply.”
- `chb711239` · chat · FN cashback_missing · app said: other_issue · audit queue 2026-08-24 (random: no topic)  
  “Hi team, when is pending cashback paid out? It is a few dollars a month, but it is my money. I need an answer today.”
- `chd861a6a` · chat · FN cashback_missing · app said: other_issue · in a digest sample, not drawn for audit  
  “Hello, I need help. When is pending cashback paid out? Besides, the app does not open after the update, white screen. It is several dollars a month, but it is my money. I need an answer today. The reference is PM-634526.”

### V3 · A payment returned after a week

'A payment was returned after a week, why?' and 'biller not found, payment returned after a week'. The readers counted them (money stuck for days); the developer had read the codebook's 'wrong biller' exclusion as covering them and wrote no rule.

**Action:** Settled by codebook v1.2: a payment that came back only after days or weeks counts as payment_stuck, so the labels hold and these are misses of the rules; the second model reader agreed. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample.

- `ch342439f` · chat · FN payment_stuck · app said: other_issue · audit queue 2026-08-17 (random: no topic)  
  “good evening a payment was returned after a week why? wasted 19 minutes on this please check :(”
- `ch97f9fae` · chat · FN payment_stuck · app said: cashback_missing · audit queue 2026-08-17 (random: has topic)  
  “So, hello, I need help. I did not get cashback for a purchase of $34 in groceries. Besides, A payment was returned after a week, why? Not the end of the world, but not what was promised. You can do better.”
- `ch49a534b` · chat · FN payment_stuck · app said: other_issue · in a digest sample, not drawn for audit  
  “URGENT. A payment was returned after a week, why?”
- `rv20c0be0` · review · FN payment_stuck · app said: other_issue · not in a weekly digest sample  
  “Honest review. It asks me to log in again and again. Also, biller not found, payment returned after a week.”

### V4 · 'Went through in the end' after a named payment or purchase

Codebook v1.1 counts a named payment that hung and went through in the end. No rule was written: in development data the same tail follows many unrelated complaints (transfers, maps, fees). One of these had partial evidence and went to the audit queue.

**Action:** Rules candidate: count the tail only when a payment, purchase, fuel, ticket or QuickPay word is in the same or the previous sentence; check precision on development data first. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. Spot-check: the second model reader read ch89a5425, chf7e3ead and rv1890446 as other_issue, as the app did; their v1.2 development labels keep payment_stuck, so the three stay open for a human reading. It agreed with the reference on rv2a43cef.

- `rv1890446` · review · FN payment_stuck · app said: no_issue · not in a weekly digest sample  
  “Insurance price changed at last step, from $169 to more. It went through in end, after 20 nervous minutes. Version 5.27.0, Orchard 11.”
- `chf7e3ead` · chat · FN payment_stuck · app said: other_issue · in a digest sample, not drawn for audit  
  “Guys, good morning. The QuickPay scanner shows a black screen with error QR-7. Camera permission is granted. How do I fix the black screen in the QR scanner? It went through in the end, after 17 nervous minutes. I use...”
- `ch89a5425` · chat · FN payment_stuck · app said: other_issue · audit queue 2026-07-13 (random: no topic)  
  “hello i need help the transit ticket i bought does not open it went through in the end afer 9 nervous minutes waiting for your reply”
- `rv2a43cef` · review · FN payment_stuck · app said: near_miss · partial evidence: payment_stuck · audit queue 2026-08-10 (near-miss)  
  “NOT HAPPY. FUEL PAYMENT FAILED AT THE PUMP. IT WENT THROUGH IN THE END, AFTER 9 NERVOUS MINUTES. DELETING THIS GARBAGE. SINCE 10 AUGUST.”

### V5 · Money held for a purchase without a 'failed' word

'The transit ticket I bought does not open. $21 of my money is held.' Rule PS11 needs the word 'failed' before 'held'.

**Action:** Rules candidate: '$X of my money is held' after a purchase. Not applied: rules v1.1 stay the frozen baseline (CODEBOOK_V1_2_DECISION_RU.md) and the v2 test is consumed for them, so a rules change needs another untouched sample. Spot-check: the second model reader read ch6c1128d as other_issue, as the app did; its v1.2 development label keeps payment_stuck, so it stays open for a human reading.

- `ch6c1128d` · chat · FN payment_stuck · app said: other_issue · in a digest sample, not drawn for audit  
  “Honestly, hi, the transit ticket I bought does not open. $21 of my money is held. Thanks in advance.”

### V6 · Codebook boundary: 'Where can I download a receipt?'

The two readers split; the adjudicator applied the clause on questions asking where an app feature lives. The developer had treated it as a how-to question (no_issue).

**Action:** Settled by codebook v1.2: a generic receipt-download question is a how-to request (no_issue), as the app said; the second model reader agreed. The test stays scored under v1.1, the codebook its labels were made with. Labels are not changed to fit predictions.

- `cha4be3ce` · chat · FN home_navigation · app said: no_issue · audit queue 2026-08-03 (random: no topic)  
  “Where can I download a receipt for my payment of $13.19?”
- `ch239e911` · chat · FN home_navigation · app said: no_issue · audit queue 2026-07-27 (random: no topic)  
  “Guys, where can I download a receipt for my payment of $39? Thank you.”

## Rules v1.0 on test v1 and pilot v1 (history)

24 errors on test v1 and 9 on pilot v1, scored once with rules v1.0. *v1.1 now* re-runs the current rules (1.1.0) on the same records against the same v1.0 labels. These records were read while writing v1.1, so this column shows what changed, not accuracy.

| Cause | Test v1 | Pilot v1 | v1.1 now handles | What was done |
|---|---|---|---|---|
| P1 · Phrase gap: customer asks for confirmation that a payment went through | 4 | 3 | 7 of 7 | Fixed in v1.1: rule PS8 (confirmation requests) and a wider PS6 (kill or close the app to check). |
| P2 · Phrase gap: the biller did not receive the payment / it took days to arrive | 4 | 1 | 5 of 5 | Fixed in v1.1: rules PS9 (payee says nothing arrived) and PS10 (payment took N days to arrive). |
| P3 · Codebook boundary: a failed payment while the money is held | 3 | 3 | 6 of 6 | Codebook v1.1 settles it: money held after a failed payment counts. Rule PS11. |
| P4 · Paraphrase outside the phrase list | 5 | 0 | 5 of 5 | Partly fixed in v1.1 (PS11 money taken without the payment going through, PS6 kill the app, PS12 spinner after confirming, CM5 'N% back, got nothing', HN12 'where can I find X after the update'). Paraphrase stays the rules' known weakness; the candidate comparison (candidates.md) found TF-IDF weaker still. |
| P5 · Sarcasm or irony without a topic word | 2 | 0 | 2 of 2 | v1.1 rules HN13 ('treasure hunt') and CR10 ('plus for whom'); irony in general is left to the audit queue. |
| B1 · Rule bug: negation check looked across a sentence boundary | 1 | 0 | 1 of 1 | Fixed in v1.1: the negation window stays inside the matched sentence; the regression test now passes. |
| B2 · Rule bug: an exclusion was too broad | 1 | 0 | 1 of 1 | Fixed in v1.1: saved billers are no longer excluded; 'list of billers' and search phrasing still are. |
| C1 · Codebook boundary: a cashback question followed by a complaint | 2 | 0 | 2 of 2 | Codebook v1.1: a pending-cashback question that complains about a shortfall counts. Rule CM6. |
| C2 · Labeler judgement: one complaint read as one topic, rules gave two | 1 | 0 | 0 of 1 | Unchanged: both readings are defensible under the codebook. |
| C3 · Labeler inconsistency between stand-ins | 1 | 0 | 0 of 1 | Still open: 'parking session did not start' is not settled by codebook v1.1, so no rule was added. |
| C4 · Codebook silent | 0 | 2 | 1 of 2 | Codebook v1.1: clutter and disappeared items count (rule HN14); 'recent searches' now counts. |
| **Total** | **24** | **9** | **30 of 33** | |

### P1 · Phrase gap: customer asks for confirmation that a payment went through

The codebook counts a payment whose status stayed unclear; the rules only knew 'restart the app to see if my payment went through'. Partial evidence was detected, so these records are routed to the analyst audit queue.

**What was done:** Fixed in v1.1: rule PS8 (confirmation requests) and a wider PS6 (kill or close the app to check).

- `ch942bb02` · test_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Hi, I need a confirmation that my payment to CityPark parking went through. It was $16 to CityPark parking. Almost missed the due date because of this. Reference PM-849177, 16 January.”
- `chc89d810` · test_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Well, hey. I need a confirmation that my payment to my landline went through. Waiting for your reply.”
- `ch48903b6` · test_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Good afternoon. I need a confirmation that my payment to my landline went through. Besides, I can't find my saved billers on the new home screen.”
- `chce4ddee` · test_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Hey. I need a confirmation that my payment to my landline went through. Reference PM-613484. Do I need to go to the office for this? Waiting for your reply!!!!!!”
- `ch8764025` · pilot_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Look, hi team, I need a confirmation that my payment to Pedalo bike rental went through. When will it be fixed? Just saying.”
- `chd137ee0` · pilot_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Hello, I need help. I need a confirmation that my payment to the school lunch account went through.”
- `ch499c716` · pilot_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Listen, hey. I need a confirmation that my payment to Pedalo bike rental went through. $16.28 of my money is gone. Please check. Come on.”

### P2 · Phrase gap: the biller did not receive the payment / it took days to arrive

Delivery-side wording ('they did not receive my payment', 'took 8 days to arrive') has no stall verb.

**What was done:** Fixed in v1.1: rules PS9 (payee says nothing arrived) and PS10 (payment took N days to arrive).

- `rvddaa5a2` · test_v1 · review · FN payment_stuck · v1.0 said: other_issue · v1.1 now: handled  
  “UPDATE: PAYMENT TO BRIGHTSIDE INSURANCE TOOK 3 DAYS TO ARRIVE, GOT A LATE FEE. IT WAS $24.32 TO CITYPARK PARKING. I AM OUT $24.32 AND NOBODY CAN SAY WHEN IT COMES BACK. UNUSABLE. HOPE SOMEONE READS THIS.”
- `ch894e5b2` · test_v1 · chat · FN payment_stuck · v1.0 said: other_issue · v1.1 now: handled  
  “Honestly, hi, the kindergarten fee says they did not receive my payment of $145.71 made on 26 February. I am out $145.71 and nobody can say when it comes back.”
- `rvd81ecf8` · test_v1 · review · FN payment_stuck · v1.0 said: cashback_rules · v1.1 now: handled  
  “First you cut the cashback, now this. Payment to my landline took 8 days to arrive, got a late fee. Will change the rating when it works. App version 5.28.0.”
- `ch2629486` · test_v1 · chat · FN payment_stuck · v1.0 said: other_issue · v1.1 now: handled  
  “Hello, CityPark parking says they did not receive my payment of $50.43 made on 16 January. Reference PM-118870.”
- `rvdd7dc3c` · pilot_v1 · review · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “used to love this app started right after the new home screen arrived paid citypark parking they say they got nothing reference pm-254288 15 july around 13:20”

### P3 · Codebook boundary: a failed payment while the money is held

Codebook v1.0 says a failed payment without a pending state is other_issue, but also that money taken while the payment shows pending counts. The stand-in labelers read 'money is still held' as pending; the rules followed the exclusion.

**What was done:** Codebook v1.1 settles it: money held after a failed payment counts. Rule PS11.

- `ch1d0793b` · test_v1 · chat · FN payment_stuck · v1.0 said: cashback_missing · v1.1 now: handled  
  “URGENT. I did not get cashback for a purchase of $17 in groceries. Also, when will $17 come back? The payment to Lumen Internet failed on 19 January and the money is still held.”
- `ch8e7a09f` · test_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Hi, when will $36 come back? The payment to the school lunch account failed on 22 January and the money is still held. On top of that, I do not remember my PIN and the recovery link does not come. It went through in t...”
- `ch7bab99d` · test_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Hello, I need help. The fuel payment failed at the pump but $21.22 was held. Please help.”
- `ch2f080df` · pilot_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “hello the fuel pyament failed at the pump but $34 was held waiting for your reply”
- `ch5b18a33` · pilot_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Good morning. The fuel payment failed at the pump but $58.30 was held. Waiting for your reply.”
- `ch66ebcf8` · pilot_v1 · chat · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Look, URGENT. The fuel payment failed at the pump but $21.99 was held. Also, online payment with the virtual card fails. Left without paying. Please check. 👎”

### P4 · Paraphrase outside the phrase list

Wording not seen in development data ('kill the app three times', 'money was taken but the payment never went through', 'the spinner kept spinning after I confirmed', 'offer said 10% back, got nothing', 'where can I find parking').

**What was done:** Partly fixed in v1.1 (PS11 money taken without the payment going through, PS6 kill the app, PS12 spinner after confirming, CM5 'N% back, got nothing', HN12 'where can I find X after the update'). Paraphrase stays the rules' known weakness; the candidate comparison (candidates.md) found TF-IDF weaker still.

- `chd1c8856` · test_v1 · chat · FN payment_stuck · v1.0 said: no_issue · v1.1 now: handled  
  “Good evening. The spinner kept spinning after I confirmed $78.55 to AquaNet Water and now the balance is lower but there is no receipt.”
- `rv8aab7c0` · test_v1 · review · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “Money was taken but the payment never went through. Left without paying. Fix it. Customer since 2024. Version 5.16.0, Orchard 14.”
- `rv5b8a926` · test_v1 · review · FN cashback_missing · v1.0 said: other_issue · v1.1 now: handled  
  “OFFER SAID 10% BACK, GOT NOTHING. IT IS SEVERAL DOLLARS A MONTH, BUT IT IS MY MONEY. DELETING THIS GARBAGE.”
- `rv6307f06` · test_v1 · review · FN payment_stuck · v1.0 said: near_miss · v1.1 now: handled  
  “One star. Payments take forever since the latest update. Had to kill the app three times to see if my payment went through. Noticed it on 22 January.”
- `ch8579916` · test_v1 · chat · FN home_navigation · v1.0 said: no_issue · v1.1 now: handled  
  “Hey. Where can I find parking after the update?”

### P5 · Sarcasm or irony without a topic word

'Great update, now paying a bill is a treasure hunt', 'Nimbus Plus. Plus for whom?'

**What was done:** v1.1 rules HN13 ('treasure hunt') and CR10 ('plus for whom'); irony in general is left to the audit queue.

- `rvadd65b2` · test_v1 · review · FN cashback_rules · v1.0 said: no_issue · v1.1 now: handled  
  “Nimbus Plus. Plus for whom? Fix it. With Nimbus since 2023.”
- `rvdbebfc9` · test_v1 · review · FN home_navigation · v1.0 said: no_issue · v1.1 now: handled  
  “Great update, now paying a bill is a treasure hunt. Moving to Zephyr.”

### B1 · Rule bug: negation check looked across a sentence boundary

'not happy. payment stuck as pending...' - the 'not' of the previous sentence cancelled the match.

**What was done:** Fixed in v1.1: the negation window stays inside the matched sentence; the regression test now passes.

- `rv19119d8` · test_v1 · review · FN payment_stuck · v1.0 said: other_issue · v1.1 now: handled  
  “not happy. payment stuck as pending over the weekend. $30 of my money is gone. 28 june, around 16:10.”

### B2 · Rule bug: an exclusion was too broad

HN1 excludes sentences with 'biller' to keep search-quality complaints out, which also dropped 'I can't find my saved billers on the new home screen'.

**What was done:** Fixed in v1.1: saved billers are no longer excluded; 'list of billers' and search phrasing still are.

- `ch48903b6` · test_v1 · chat · FN home_navigation · v1.0 said: near_miss · v1.1 now: handled  
  “Good afternoon. I need a confirmation that my payment to my landline went through. Besides, I can't find my saved billers on the new home screen.”

### C1 · Codebook boundary: a cashback question followed by a complaint

'When is pending cashback paid out? ... $135 less than I was promised' - the codebook calls the question no_issue but the labeler read the second sentence as a complaint.

**What was done:** Codebook v1.1: a pending-cashback question that complains about a shortfall counts. Rule CM6.

- `ch077dfa0` · test_v1 · chat · FN cashback_missing · v1.0 said: other_issue · v1.1 now: handled  
  “Hello, I need help. When is pending cashback paid out? Not the end of the world, but not what was promised. Thanks in advance.”
- `ch88c8c89` · test_v1 · chat · FN cashback_missing · v1.0 said: other_issue · v1.1 now: handled  
  “Hi team, when is pending cashback paid out? That is $135.33 less than I was promised! Do I need to go to the office for this? Waiting for your reply!”

### C2 · Labeler judgement: one complaint read as one topic, rules gave two

'cashback ... not credited, only $2 came' next to 'I want the old conditions back': the labeler judged it a rules complaint only.

**What was done:** Unchanged: both readings are defensible under the codebook.

- `ch79d1de1` · test_v1 · chat · FP cashback_missing · v1.0 said: cashback_missing;cashback_rules · v1.1 now: still wrong  
  “I want the old cashback conditions back or I close my account. The cashback for my groceries purchases was not credited, only $2 came.”

### C3 · Labeler inconsistency between stand-ins

'parking session did not start ... it went through in the end' was other_issue for one stand-in and payment_stuck for another on the same pattern.

**What was done:** Still open: 'parking session did not start' is not settled by codebook v1.1, so no rule was added.

- `ch259963d` · test_v1 · chat · FN payment_stuck · v1.0 said: other_issue · v1.1 now: still wrong  
  “good afternoon my parking session did not start and i got a fine it went through in the end after 18 nervous minutes what should i do?”

### C4 · Codebook silent

'Icons all look the same now' and 'Where did my recent searches go?' are not settled by v1.0.

**What was done:** Codebook v1.1: clutter and disappeared items count (rule HN14); 'recent searches' now counts.

- `rv2f2724c` · pilot_v1 · review · FN home_navigation · v1.0 said: no_issue · v1.1 now: handled  
  “Icons all look the same now. So many banners and stories, I just want my payments. Irritating, but I can live with it. Four stars until it is fixed.”
- `rv468f433` · pilot_v1 · review · FP home_navigation · v1.0 said: home_navigation · v1.1 now: still wrong  
  “Where did my recent searches go? Irritating, but I can live with it.”
