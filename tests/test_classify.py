"""Rule regression tests. Every positive phrasing has a nearby counterexample (plan, step 2).

All texts are development examples (the plan's worked examples or dev-partition phrasings);
none comes from the frozen test set or the pilot sample.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from nimbus.classify import Classifier  # noqa: E402

C = Classifier()


def topics(text):
    return set(C.classify(text).topics)


class WorkedExamples(unittest.TestCase):
    def test_rve891ae0_payment_stuck_with_span(self):
        text = ("Payment stuck as pending over the weekend. Could not pay at all, had to use another app. "
                "Uninstalling. Galaxia M3, version 4.11.0, since 12 September.")
        r = C.classify(text)
        self.assertEqual(r.topics, ["payment_stuck"])
        ev = r.evidence[0]
        self.assertEqual(ev.rule_id, "PS1")
        self.assertEqual(text[ev.start:ev.end], ev.matched)
        self.assertTrue(ev.matched.lower().startswith("payment stuck"))

    def test_chc5da17b_pending_verification_is_not_a_stuck_payment(self):
        text = ("Hello, where can I see the fees before paying? Besides, my verification has been pending "
                "for 10 days. Please help. My phone is Orchard Mini 6, app version 5.4.0. \U0001F92C")
        self.assertEqual(topics(text), set())
        self.assertEqual(C.classify(text).status, "other_issue")

    def test_ch9993c8b_payment_found_despite_card_tag(self):
        text = ("Hello, payment is stuck in processing, can you push it through? On top of that, my card is "
                "blocked, how do I unblock it? Left without paying.")
        self.assertEqual(topics(text), {"payment_stuck"})

    def test_rvca1ad08_emoji_only_is_no_issue(self):
        self.assertEqual(C.classify("❤️").status, "no_issue")

    def test_empty_text_is_its_own_condition(self):
        self.assertEqual(C.classify("").status, "empty")
        self.assertEqual(C.classify("   ").status, "empty")


class PaymentStuck(unittest.TestCase):
    positives = [
        "My bill payment hangs in processing.",
        "Payment to Lumen Internet pending for 6 days.",
        "Got error P-504 after the payment hung.",
        "Paid for parking, money gone, screen frozen.",
        "Bill payment hangs after I press confirm.",
        "The confirmation screen hangs every time I pay.",
        "I had to restart the app twice to see if my payment went through.",
        "I was charged twice because the first payment looked frozen.",
        "Tried to pay my landline, the wheel just keeps spinning.",
    ]
    negatives = [
        "Transfer hangs in review.",
        "The transfer of $12.50 from 3 May is still processing.",
        "Paying used to take ten seconds, and my verification is still pending.",
        "Freezes after the splash screen.",
        "How do I freeze my card?",
        "Payments are broken as usual.",
        "Parking map is outdated. It went through in the end, after 7 nervous minutes.",
        "When is pending cashback paid out?",
    ]

    def test_positives(self):
        for t in self.positives:
            with self.subTest(t=t):
                self.assertIn("payment_stuck", topics(t))

    def test_negatives(self):
        for t in self.negatives:
            with self.subTest(t=t):
                self.assertNotIn("payment_stuck", topics(t))


class HomeNavigation(unittest.TestCase):
    positives = [
        "I can't find where to pay in the new layout.",
        "Took me 6 minutes to find the transfer button.",
        "QuickPay moved again, now it is under the Hub.",
        "Everything I use is now buried three taps deep.",
        "The new home screen is a maze.",
        "Give us back the old menu.",
        "Search is now the only way to find parking.",
        "Where did the bottom menu go?",
        "Hello, where is the list of all services?",
    ]
    negatives = [
        "Search cannot find my biller by name.",
        "Ever since the redesign things keep breaking.",
        "How do I pin a service to the home screen?",
        "Where is my plastic card?",
        "Everything is easy to find.",
        "Clean and simple main screen.",
        "I found a way around it, but it takes twice as long.",
    ]

    def test_positives(self):
        for t in self.positives:
            with self.subTest(t=t):
                self.assertIn("home_navigation", topics(t))

    def test_negatives(self):
        for t in self.negatives:
            with self.subTest(t=t):
                self.assertNotIn("home_navigation", topics(t))


class Cashback(unittest.TestCase):
    missing = [
        "Cashback pending forever.",
        "Promised cashback not credited for 12 days.",
        "Bought through a partner offer, no cashback.",
        "Feel cheated, the partner offer cashback of $22.40 never came.",
        "Double cashback weeks, and my cashback did not double.",
        "I did not get cashback for a purchase of $39.84 in groceries.",
    ]
    rules = [
        "Lower caps, fewer categories, same fees.",
        "Cashback on fuel dropped from 5% to 2%.",
        "Got $2.30 cashback instead of the usual $16.73.",
        "Nimbus Plus is a downgrade.",
        "Nobody told me about the $10 cap.",
        "Thanks for the generous $2 cashback, I'll try not to spend it all at once.",
        "Pharmacies no longer counts for cashback.",
    ]
    neither = [
        "Referral bonus promised, never paid.",
        "Cheated on the referral bonus, $15 never came.",
        "When is pending cashback paid out?",
        "Cashback actually arrives, $12 last month.",
        "Add cashback for public transport.",
        "Which categories give cashback this month?",
        "Hidden fees are a scam.",
    ]

    def test_missing(self):
        for t in self.missing:
            with self.subTest(t=t):
                self.assertEqual(topics(t), {"cashback_missing"})

    def test_rules(self):
        for t in self.rules:
            with self.subTest(t=t):
                self.assertEqual(topics(t), {"cashback_rules"})

    def test_neither(self):
        for t in self.neither:
            with self.subTest(t=t):
                self.assertFalse(topics(t) & {"cashback_missing", "cashback_rules"})


class Mechanics(unittest.TestCase):
    def test_typo_repair_keeps_offsets(self):
        text = "Feel cheated, the partner offer casback of $25 neer came."
        r = C.classify(text)
        self.assertEqual(r.topics, ["cashback_missing"])
        self.assertEqual(text[r.evidence[0].start:r.evidence[0].end], r.evidence[0].matched)

    def test_real_words_are_not_repaired(self):
        self.assertNotIn("payment_stuck", topics("Saying it again: sending money is slow."))

    def test_multi_topic_record(self):
        text = ("I had to restart the app twice to see if my payment went through. "
                "On top of that, cashback for pharmacies never arrived.")
        self.assertEqual(topics(text), {"payment_stuck", "cashback_missing"})

    def test_vague(self):
        for t in ("Bad", "Scam", "Cheated."):
            with self.subTest(t=t):
                self.assertEqual(C.classify(t).status, "vague")

    def test_identifiable_area_without_evidence_is_near_miss(self):
        # The plan's "identifiable issue with insufficient evidence": it names payments but not a stall.
        # It goes to the analyst audit queue; evaluation maps near_miss to the codebook's `vague`.
        r = C.classify("Payments are broken as usual.")
        self.assertEqual((r.status, r.near_miss), ("near_miss", ["payment_stuck"]))


if __name__ == "__main__":
    unittest.main()


class KnownFailuresV1(unittest.TestCase):
    """Bugs found by the single test scoring (evaluation/results/known_failures.md, B1/B2).

    Marked expectedFailure: rules v1.0.0 stay locked so the published numbers remain valid.
    When v1.1 ships, remove the decorator; the test must then pass.
    """

    @unittest.expectedFailure
    def test_b1_negation_must_not_cross_sentences(self):
        self.assertIn("payment_stuck", topics("Not happy. Payment stuck as pending over the weekend."))

    @unittest.expectedFailure
    def test_b2_saved_billers_on_home_is_navigation(self):
        self.assertIn("home_navigation", topics("I can't find my saved billers on the new home screen."))
