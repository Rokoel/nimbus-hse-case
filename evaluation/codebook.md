# Nimbus labeling codebook v1.0

This codebook defines the reference labels for the frozen test set and the pilot sample.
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

**Exclude:**
* transfers between people or to bank accounts (`transfer is stuck in review`, `the transfer ... is still processing`) → `other_issue`;
* verification or identity checks pending → `other_issue`;
* cashback or referral bonus "pending" → see the cashback topics / `other_issue`;
* the app freezing at start-up or after the splash screen, without a payment → `other_issue`;
* freezing a card (the card-freeze feature) → not a stuck payment;
* a payment *rejected* or *failed* with no hang or pending state, wrong biller, fees → `other_issue`;
* "It went through in the end, after N nervous minutes" **on its own**: it does not say what was waiting;
* "Payments are broken (as usual)" with no detail → `vague`.

**Positive:** "Payment stuck as pending over the weekend." · "My bill payment hangs in processing." ·
"Payment to Lumen Internet pending for 6 days." · "Got error P-504 after the payment hung." ·
"Paid for parking, money gone, screen frozen." · "Bill payment hangs after I press confirm."
**Negative:** "Transfer hangs in review." · "My verification has been pending for 10 days." ·
"Freezes after the splash screen." · "How do I freeze my card?" · "Payments are broken as usual."

## Topic 2 · `home_navigation` (owner: Home)

**Include:** the customer cannot find, or struggles to reach, a feature, button, service or screen; a feature
moved, vanished or got renamed so they cannot find it; things are now buried or hidden deeper in menus;
search has become the only way to reach something; the new home screen, menu or layout is described as
confusing, a maze, a mess or cluttered; requests to bring back the old home screen, menu or layout; questions
asking where an app feature, tab, menu or settings screen has gone or now lives ("Where did the bottom menu go?",
"Where is the list of all services?").

**Exclude:**
* blaming the redesign for some other fault without a finding/navigation problem ("Ever since the redesign
  things keep breaking", "You were busy redrawing the home screen and broke this") → label the other fault;
* search *quality* (search cannot find a biller by name, a biller on page 3 of results) → `other_issue`;
* customisation wishes and how-to questions ("Let me remove banners", "How do I pin a service?") → `no_issue`;
* "Where is my plastic card?" (a physical card delivery) → `other_issue`;
* "I found a way around it, but it takes twice as long" **on its own**;
* praise ("Clean and simple main screen", "Everything is easy to find").

**Positive:** "I can't find where to pay in the new layout." · "Took me 6 minutes to find the transfer button." ·
"QuickPay moved again, now it is under the Hub." · "Everything I use is now buried three taps deep." ·
"The new home screen is a maze." · "Give us back the old menu." · "Search is now the only way to find parking."
**Negative:** "Search cannot find my biller by name." · "Ever since the redesign things keep breaking." ·
"How do I pin a service to the home screen?" · "Where is my plastic card?"

## Topic 3 · `cashback_missing` (owner: Loyalty)

**Include:** cashback the customer expected for a purchase, partner offer or campaign was not credited, is
late, stays pending "forever", or did not double during a double-cashback promotion.

**Exclude:** referral, invite or welcome bonuses (Growth) → `other_issue`; questions about when pending
cashback is paid, with no complaint → `no_issue`; cashback that is *lower because of the rules* → topic 4.

**Positive:** "Cashback pending forever." · "Promised cashback not credited for 12 days." ·
"Bought through a partner offer, no cashback." · "Feel cheated, the partner offer cashback of $22 never came." ·
"Double cashback weeks, and my cashback did not double." · "Cashback for groceries never arrived."
**Negative:** "Referral bonus promised, never paid." · "When is pending cashback paid out?" ·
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
"Thanks for the generous $2 cashback, I'll try not to spend it all at once."
**Negative:** "Add cashback for public transport." · "Which categories give cashback this month?" ·
"Hidden fees are a scam."

## Adjudication

The pilot used one labeler (a documented stand-in, see the README) and a human spot-check of a random
subset. Disagreements found in the spot-check are settled by re-reading this codebook; if the codebook is
silent, the case is logged in `evaluation/results/known_failures.md` and the codebook is versioned up.
