# Nimbus labeling codebook v1.2

This codebook defines the reference labels for the evaluation sets. v1.1 settles the boundary cases
found after scoring v1.0 (listed under *Changes from v1.0* at the end); the definitions are otherwise unchanged.
The v1 test and pilot labels were made with v1.0 (`codebook_v1.0.md`) and stay as they are.
Labelers read **only the customer's text**. They do not see the star rating, the Support category,
the date, the app version or any prediction. Release timing never decides a label.

## What you assign

For each record:

1. **topics**: every priority topic the text gives evidence for (zero, one or several).
2. **residual**: only when no topic applies, exactly one of:

| residual | Use when |
|---|---|
| `empty` | There is no text (a rating without a comment). |
| `no_issue` | No problem is stated: praise, thanks, neutral remarks, emoji, feature wishes, how-to or information questions that do not report a problem. |
| `other_issue` | A concrete problem is stated, but it is outside the four topics (e.g. a blocked card, a delayed transfer, verification pending, a crash at start-up, a referral bonus, fees). |
| `vague` | The customer is unhappy but gives too little detail to name the issue: "Bad", "Scam", "Cheated.", "Broken again", "Payments are broken as usual", "Nothing works". |

A record with a topic may also mention other problems; you do not need to record them.

## General rules

* **Evidence, not guesswork.** Assign a topic only if the text itself states the issue. Do not infer it
  from the rating, the tone, or a release the customer mentions.
* **Questions.** A question that asks how something works is not a complaint ("How do I pay my bill?",
  "When is pending cashback paid out?", "Which categories give cashback this month?").
  A question that *reports* the problem is ("Payment is stuck in processing, can you push it through?",
  "Nobody told me about the $10 cap, is it true pharmacies are out?").
* **Negation and praise.** "Payments never get stuck", "everything is easy to find", "cashback actually
  arrives" are not complaints.
* **Resolved problems still count.** "My payment hung for 5 minutes" counts even if it later went through.
* **Sarcasm counts** when the meaning is clear ("Thanks for the generous $2 cashback, I'll try not to spend
  it all at once" = complaint about reduced cashback).
* **Several topics.** Label each topic that has its own evidence. Two complaints in one chat are two labels.

## Topic 1 · `payment_stuck` (owner: Payments)

**Include:** an in-app payment or purchase that hung, froze, stayed pending or processing, did not complete,
or whose status stayed unclear: bill and utility payments, payments to a named biller, QR / Scan & Pay /
QuickPay, parking, fuel, plan top-ups and other in-app purchases. Includes the confirmation screen or the
confirm button hanging while paying, money taken while the payment shows pending, being charged twice
because the first payment looked frozen, and having to restart the app to see whether a payment went through.
Also included (v1.1):
* the customer asks for confirmation that a payment went through, or says they cannot tell whether it did;
* the payee or biller says the payment never arrived, or the payment took hours or days to arrive;
* a payment failed but the money was taken or is held;
* a payment that hung and "went through in the end", when the text names the payment that was waiting
  ("my parking payment went through in the end, after 18 nervous minutes").

**Exclude:**
* transfers between people or to bank accounts (`transfer is stuck in review`, `the transfer ... is still processing`) → `other_issue`;
* verification or identity checks pending → `other_issue`;
* cashback or referral bonus "pending" → see the cashback topics / `other_issue`;
* the app freezing at start-up or after the splash screen, without a payment → `other_issue`;
* freezing a card (the card-freeze feature) → not a stuck payment;
* a payment *rejected* or *failed* with no hang, no pending state and no money taken or held, wrong biller,
  fees → `other_issue`;
* an ordinary refund or return with no delay stated ("I returned the order and got a refund") → `other_issue`;
* "It went through in the end, after N nervous minutes" **on its own**, with no payment named: it does not say
  what was waiting;
* "Payments are broken (as usual)" with no detail → `vague`.

Also included (v1.2): a payment that came back only after days or weeks, because the text identifies the
payment's money as held up in the meantime ("A payment was returned after a week, why?", "Biller not found,
payment returned after a week").

**Positive:** "Payment stuck as pending over the weekend." · "My bill payment hangs in processing." ·
"Payment to Lumen Internet pending for 6 days." · "Got error P-504 after the payment hung." ·
"Paid for parking, money gone, screen frozen." · "Bill payment hangs after I press confirm." ·
"I need a confirmation that my payment to the water company went through." · "The fuel payment failed at the pump
but $21 was held." · "Payment to my landline took 8 days to arrive, got a late fee." · "The kindergarten says
they did not receive my payment." · "Money was taken but the payment never went through."
**Negative:** "Transfer hangs in review." · "My verification has been pending for 10 days." ·
"Freezes after the splash screen." · "How do I freeze my card?" · "Payments are broken as usual."

## Topic 2 · `home_navigation` (owner: Home)

**Include:** the customer cannot find, or struggles to reach, a feature, button, service or screen; a feature
moved, vanished or got renamed so they cannot find it; things are now buried or hidden deeper in menus;
search has become the only way to reach something; the new home screen, menu or layout is described as
confusing, a maze, a mess or cluttered; requests to bring back the old home screen, menu or layout; questions
asking where an app feature, tab, menu or settings screen has gone or now lives ("Where did the bottom menu go?",
"Where is the list of all services?").
Also included (v1.1): clutter that makes it hard to find or reach things (banners, stories, look-alike icons:
"So many banners, I just want my payments"); a familiar item that disappeared from Home or the navigation
(saved billers, recent searches, a shortcut); irony that clearly says finding something is hard ("now paying a
bill is a treasure hunt").

**Exclude:**
* blaming the redesign for some other fault without a finding/navigation problem ("Ever since the redesign
  things keep breaking", "You were busy redrawing the home screen and broke this") → label the other fault;
* search *quality* (search cannot find a biller by name, a biller on page 3 of results) → `other_issue`;
* customisation wishes and how-to questions ("Let me remove banners", "How do I pin a service?") → `no_issue`;
* a generic question about how or where to download a receipt or statement ("Where can I download a receipt for
  my payment of $13?") is a how-to request → `no_issue` (v1.2). It counts only when the text says the receipt
  feature went missing or became hard to reach on the redesigned Home or menu ("Since the new home screen I
  can't find where receipts went");
* "Where is my plastic card?" (a physical card delivery) → `other_issue`;
* "I found a way around it, but it takes twice as long" **on its own**;
* praise ("Clean and simple main screen", "Everything is easy to find");
* taste about the look with no finding or reaching problem ("the new colours are ugly") → `other_issue`.

**Positive:** "I can't find where to pay in the new layout." · "Took me 6 minutes to find the transfer button." ·
"QuickPay moved again, now it is under the Hub." · "Everything I use is now buried three taps deep." ·
"The new home screen is a maze." · "Give us back the old menu." · "Search is now the only way to find parking."
**Negative:** "Search cannot find my biller by name." · "Ever since the redesign things keep breaking." ·
"How do I pin a service to the home screen?" · "Where is my plastic card?"

## Topic 3 · `cashback_missing` (owner: Loyalty)

**Include:** cashback the customer expected for a purchase, partner offer or campaign was not credited, is
late, stays pending "forever", or did not double during a double-cashback promotion. A question about pending
cashback counts only when the same text gives **explicit evidence of a shortfall or a delay** (v1.2): an amount
less than promised, "still not paid after 3 weeks", "pending for a month" ("When is pending cashback paid out?
That is $135 less than I was promised!"). Frustration alone is not that evidence: "When is pending cashback paid
out? I am thinking of closing my account" and "... it is a few dollars, but it is my money" → `no_issue`.

**Exclude:** referral, invite or welcome bonuses (Growth) → `other_issue`; questions about when pending
cashback is paid, with no complaint → `no_issue`; cashback that is *lower because of the rules* → topic 4.

**Positive:** "Cashback pending forever." · "Promised cashback not credited for 12 days." ·
"Bought through a partner offer, no cashback." · "Feel cheated, the partner offer cashback of $22 never came." ·
"Double cashback weeks, and my cashback did not double." · "Cashback for groceries never arrived."
**Negative:** "Referral bonus promised, never paid." · "When is pending cashback paid out?" ·
"When is pending cashback paid out? I am seriously thinking of closing the account." ·
"Cashback actually arrives, $12 last month."

## Topic 4 · `cashback_rules` (owner: Loyalty; rules set by Finance)

**Include:** complaints about the cashback programme's rules or their change: lower caps, fewer or useless
categories, lower rates, categories removed, the programme renamed or downgraded (Nimbus Plus), rules changed
quietly or without warning, cashback "cut" or "slashed", cashback now much lower than usual for the same
spending, wanting the old conditions back, feeling cheated *by the new rules*.

**Exclude:** wishes for new cashback categories or features ("Add cashback for pharmacies", "Let us choose our
own categories", "Show cashback in money") → `no_issue`; questions about the rules with no complaint
("How does the cashback programme work?", "Where can I see the new rules?") → `no_issue`; "Cheated." or
"Scam" alone → `vague`; hidden fees → `other_issue`.

**Positive:** "Lower caps, fewer categories, same fees." · "The cap is now $10 a month, it used to be $25." ·
"Cashback on fuel dropped from 5% to 2%." · "Got $2.30 cashback instead of the usual $16.73." ·
"Nimbus Plus is a downgrade." · "Nobody told me about the $10 cap." ·
"Thanks for the generous $2 cashback, I'll try not to spend it all at once." · "Nimbus Plus. Plus for whom?"
**Negative:** "Add cashback for public transport." · "Which categories give cashback this month?" ·
"Hidden fees are a scam."

## Adjudication

The fresh test set (v2) is labeled **twice, independently**: two readers who see only this codebook and the
texts, not the rules, the predictions or each other's labels. Where they disagree, a third reader settles the
item from the codebook and states the deciding rule. All three judgments are kept in
`evaluation/data/labels/`. The v1 sets had one reader per item; that is why they are reported as provisional.
From v1.2, development items labeled under an older version are **reconciled**: a new blind reading under
v1.2 is compared with the earlier label, and a third reader settles every difference. Earlier labels, readers
and reasons stay in the repository.
If the codebook is silent on a case, the case is logged in `evaluation/results/known_failures.md` and the
codebook is versioned up; labels are never changed to fit a prediction.

## Changes from v1.1 (v1.2)

Proposed in `TFIDF_CLASSIFIER_PROPOSAL.md` (second audit) and ratified by the team in
`CODEBOOK_V1_2_DECISION_RU.md`, which approves the edition of commit e0bfed6. This file is that edition; only this
status note has changed. The decision's table restates the four boundaries, including that a record gets both
cashback topics only when the text supports each one separately (an under-credited purchase, and worse terms).

* `cashback_missing`: a pending-cashback timing question needs explicit evidence of a shortfall or delay;
  general frustration is not enough.
* `payment_stuck`: a payment returned after days or weeks counts when the text identifies the payment's money
  as delayed; an ordinary refund does not.
* `home_navigation`: a generic receipt-download question is a how-to request (`no_issue`); a receipt feature that
  went missing on the redesigned Home can be navigation trouble.
* Reconciliation: development items labeled under v1.0 or v1.1 are re-read under v1.2 before they are used for
  training; earlier labels and reasons are kept.

## Changes from v1.0 (v1.1)

* `payment_stuck`: confirmation requests, payee non-receipt or slow arrival, money held after a failed payment,
  and a named payment that "went through in the end" are included. These were the disputed cases in v1.
* `home_navigation`: clutter that hides features, a disappeared item such as saved billers or recent searches,
  and clear irony are included; taste about the look alone is excluded.
* `cashback_missing`: a pending-cashback question that also complains the money is missing or short is included.
* Adjudication: two independent readers plus a third for disagreements.
