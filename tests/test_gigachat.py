"""GigaChat candidate: the request contract, answer validation, retries, the cache key, offline replay, the held
week, examples per fold and rollback. No network: the API is replaced by a fake transport."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
from nimbus import build, config, digest, web  # noqa: E402
from nimbus import gigachat as gc  # noqa: E402
from nimbus.classify import Classifier  # noqa: E402

TEXT = "My bill payment is still pending. My cashback for groceries never arrived."


def answer(topics, residual=""):
    return json.dumps({"topics": [{"id": t, "quote": q} for t, q in topics], "residual": residual})


class FakeTransport:
    """Scripted responses for chat calls; the token endpoint always answers. Records every request."""

    def __init__(self, chat_responses):
        self.chat = list(chat_responses)
        self.calls = []

    def __call__(self, method, url, headers, body, timeout):
        self.calls.append((method, url, headers, body))
        if url == gc.OAUTH_URL:
            return 200, json.dumps({"access_token": "tok", "expires_at": 4102444800000}).encode()
        status, content = self.chat.pop(0)
        if status != 200:
            return status, json.dumps({"status": status, "message": "scripted"}).encode()
        return 200, json.dumps({"choices": [{"message": {"role": "assistant", "content": content},
                                             "finish_reason": "stop"}], "model": "GigaChat-test:1",
                                "usage": {"prompt_tokens": 100, "completion_tokens": 20,
                                          "total_tokens": 120}}).encode()


def client(responses):
    t = FakeTransport(responses)
    return gc.GigaChatClient("a2V5", transport=t), t


class Validation(unittest.TestCase):
    def test_several_topics_with_verbatim_quotes(self):
        a, err = gc.validate(answer([("payment_stuck", "My bill payment is still pending"),
                                     ("cashback_missing", "My cashback for groceries never arrived")]), TEXT)
        self.assertIsNone(err)
        self.assertEqual([t["id"] for t in a["topics"]], ["payment_stuck", "cashback_missing"])
        for t in a["topics"]:
            self.assertEqual(TEXT[t["start"]:t["end"]], t["quote"])
        self.assertIsNone(a["residual"])

    def test_quote_with_other_whitespace_maps_back_to_the_text(self):
        text = "Hi,\nmy   payment is\tstuck."
        a, err = gc.validate(answer([("payment_stuck", "my payment is stuck")]), text)
        self.assertIsNone(err)
        t = a["topics"][0]
        self.assertEqual(text[t["start"]:t["end"]], "my   payment is\tstuck")

    def test_invalid_answers(self):
        bad = {
            "quote not in the text": answer([("payment_stuck", "my transfer is stuck")]),
            "unknown topic": answer([("fees", "My bill payment")]),
            "duplicate topic": answer([("payment_stuck", "My bill payment"), ("payment_stuck", "still pending")]),
            "no residual": answer([], ""),
            "empty is local only": answer([], "empty"),
            "not JSON": "payment_stuck",
            "no list": json.dumps({"topics": "payment_stuck"}),
            "empty quote": answer([("payment_stuck", " ")]),
        }
        for name, content in bad.items():
            a, err = gc.validate(content, TEXT)
            self.assertIsNone(a, name)
            self.assertTrue(err, name)

    def test_residual_without_topics(self):
        a, err = gc.validate(answer([], "no_issue"), "Thanks, great app")
        self.assertEqual((a["topics"], a["residual"], err), ([], "no_issue", None))


class Contract(unittest.TestCase):
    def test_only_the_text_is_sent_and_headers_follow_the_api(self):
        c, t = client([(200, answer([("payment_stuck", "My bill payment is still pending")]))])
        e = gc.ask(c, TEXT, "SYSTEM", "GigaChat-test", {"temperature": 0.1})
        self.assertEqual(e["status"], "ok")
        (m1, u1, h1, b1), (m2, u2, h2, b2) = t.calls
        self.assertEqual((m1, u1), ("POST", gc.OAUTH_URL))
        self.assertEqual(h1["Authorization"], "Basic a2V5")
        self.assertIn("RqUID", h1)
        self.assertEqual(b1, b"scope=GIGACHAT_API_PERS")
        self.assertEqual((m2, u2), ("POST", gc.BASE_URL + "/chat/completions"))
        self.assertEqual(h2["Authorization"], "Bearer tok")
        self.assertTrue(h2["User-Agent"])
        body = json.loads(b2)
        self.assertEqual(set(body), {"model", "messages", "response_format", "temperature"})
        self.assertEqual(body["messages"], [{"role": "system", "content": "SYSTEM"},
                                            {"role": "user", "content": TEXT}])
        self.assertEqual(body["response_format"]["type"], "json_schema")
        self.assertTrue(body["response_format"]["strict"])

    def test_retry_then_valid(self):
        slept = []
        c, _ = client([(429, ""), (200, answer([], "no_issue"))])
        e = gc.ask(c, "Love it", "S", "M", {}, sleep=slept.append)
        self.assertEqual((e["status"], e["attempts"], len(slept)), ("ok", 2, 1))
        self.assertIn("429", e["errors"][0])

    def test_wrong_quote_three_times_is_stored_as_invalid(self):
        c, _ = client([(200, answer([("payment_stuck", "invented quote")]))] * 3)
        e = gc.ask(c, TEXT, "S", "M", {})
        self.assertEqual((e["status"], e["attempts"], e["answer"]), ("invalid", 3, None))
        self.assertEqual(len(e["errors"]), 3)
        self.assertEqual(e["usage"]["total_tokens"], 360)

    def test_invalid_answer_is_sent_back_for_repair(self):
        bad = answer([("home_navigation", "My bill payment"), ("home_navigation", "is still pending")])
        c, t = client([(200, bad), (200, answer([("payment_stuck", "My bill payment is still pending")]))])
        e = gc.ask(c, TEXT, "SYSTEM", "M", {})
        self.assertEqual((e["status"], e["attempts"], e["repair_sha256"]), ("ok", 2, gc.REPAIR_SHA256))
        first, second = (json.loads(b)["messages"] for _, u, _, b in t.calls if u != gc.OAUTH_URL)
        self.assertEqual(first, [{"role": "system", "content": "SYSTEM"}, {"role": "user", "content": TEXT}])
        self.assertEqual(second[:2], first)
        self.assertEqual(second[2], {"role": "assistant", "content": bad})
        self.assertEqual(second[3]["role"], "user")
        self.assertIn("duplicate topic home_navigation", second[3]["content"])
        self.assertEqual(len(second), 4)

    def test_empty_answer_repeats_the_original_request(self):
        c, t = client([(200, ""), (200, answer([], "no_issue"))])
        e = gc.ask(c, "Love it", "S", "M", {})
        self.assertEqual((e["status"], e["attempts"]), ("ok", 2))
        first, second = (json.loads(b) for _, u, _, b in t.calls if u != gc.OAUTH_URL)
        self.assertEqual(first, second)

    def test_client_error_is_not_retried(self):
        c, t = client([(400, "")])
        e = gc.ask(c, TEXT, "S", "M", {})
        self.assertEqual((e["status"], e["attempts"]), ("api_error", 1))

    def test_payment_required_stops_the_run(self):
        c, _ = client([(402, "")])
        with self.assertRaises(gc.BudgetExhausted):
            gc.ask(c, TEXT, "S", "M", {})

    def test_expired_token_is_refreshed_once(self):
        c, t = client([(401, ""), (200, answer([], "vague"))])
        e = gc.ask(c, "Bad", "S", "M", {})
        self.assertEqual(e["status"], "ok")
        self.assertEqual(sum(u == gc.OAUTH_URL for _, u, _, _ in t.calls), 2)

    def test_cache_key_covers_text_codebook_schema_prompt_model_and_parameters(self):
        base = dict(text="t", codebook_sha256="c", prompt_sha256="p", model="m", params={"temperature": 0.1})
        k0 = gc.cache_key(**base)
        for field, other in (("text", "t2"), ("codebook_sha256", "c2"), ("prompt_sha256", "p2"), ("model", "m2"),
                             ("params", {"temperature": 0.2})):
            self.assertNotEqual(gc.cache_key(**dict(base, **{field: other})), k0, field)
        self.assertNotEqual(gc.cache_key(**base, schema_sha256="s2"), k0)


def frozen_config(folder: Path, model="GigaChat-test") -> Path:
    prompt = gc.system_prompt()
    cfg = {"variant": "minimal", "model": model, "params": dict(gc.DEFAULT_PARAMS),
           "schema_sha256": gc.SCHEMA_SHA256, "codebook_sha256": "cb", "system_prompt": prompt,
           "prompt_sha256": gc.sha256(prompt), "examples": [], "quality": None}
    p = folder / "gigachat.json"
    p.write_text(json.dumps(cfg), encoding="utf-8")
    return p


def cache_entry(cfg: dict, text: str, status="ok", topics=(), residual=None) -> dict:
    ans = None
    if status == "ok":
        ans = {"topics": [{"id": t, "quote": q, "start": text.index(q), "end": text.index(q) + len(q)}
                          for t, q in topics], "residual": residual}
    return {"key": gc.cache_key(text, cfg["codebook_sha256"], cfg["prompt_sha256"], cfg["model"], cfg["params"]),
            "status": status, "answer": ans, "errors": [], "attempts": 1, "usage": {}, "seconds": 0.1}


class Replay(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.frozen = frozen_config(self.tmp)
        self.cfg = json.loads(self.frozen.read_text(encoding="utf-8"))
        self.cache = self.tmp / "cache.jsonl"
        gc.append_cache(cache_entry(self.cfg, TEXT, topics=[("payment_stuck", "My bill payment is still pending"),
                                                            ("cashback_missing", "My cashback for groceries never "
                                                                                 "arrived")]), self.cache)
        gc.append_cache(cache_entry(self.cfg, "Great app", residual="no_issue"), self.cache)
        gc.append_cache(cache_entry(self.cfg, "Broken quote", status="invalid"), self.cache)
        self.clf = gc.GigaChatClassifier(self.frozen, self.cache)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_replay_from_cache(self):
        r = self.clf.classify(TEXT)
        self.assertEqual((r.status, r.topics), ("topic", ["payment_stuck", "cashback_missing"]))
        for ev in r.evidence:
            self.assertEqual(TEXT[ev.start:ev.end], ev.matched)
            self.assertEqual(ev.model, self.clf.version)
            self.assertIsNone(ev.score)
        self.assertEqual(self.clf.classify("Great app").status, "no_issue")

    def test_empty_text_is_answered_locally(self):
        self.assertEqual(self.clf.classify("  \n").status, "empty")

    def test_missing_or_invalid_answer_is_a_model_error(self):
        self.assertEqual(self.clf.classify("Never asked").status, "model_error")
        self.assertEqual(self.clf.classify("Broken quote").status, "model_error")

    def test_a_changed_prompt_does_not_replay_old_answers(self):
        cfg = dict(self.cfg, system_prompt=self.cfg["system_prompt"] + " ", prompt_sha256=gc.sha256(
            self.cfg["system_prompt"] + " "))
        p = self.tmp / "other.json"
        p.write_text(json.dumps(cfg), encoding="utf-8")
        self.assertEqual(gc.GigaChatClassifier(p, self.cache).classify(TEXT).status, "model_error")

    def test_tampered_prompt_is_refused(self):
        p = self.tmp / "bad.json"
        p.write_text(json.dumps(dict(self.cfg, system_prompt="something else")), encoding="utf-8")
        with self.assertRaises(AssertionError):
            gc.GigaChatClassifier(p, self.cache)


class TrialDesign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gigachat_trial as trial
        import dev_base
        cls.trial, cls.dev = trial, dev_base
        cls.items = trial.items_nonempty()

    def test_examples_come_only_from_the_training_part_and_never_from_the_reserve(self):
        reserve = self.dev.reserved_ids()
        fold = {it["id"]: it["outer"] for it in self.items}
        for f in range(self.dev.OUTER):
            ex = self.trial.examples_for(self.items, f)
            self.assertGreaterEqual(len(ex), 8)
            self.assertFalse({x["id"] for x in ex} & reserve)
            self.assertTrue(all(fold[x["id"]] != f for x in ex), f)

    def test_development_base_is_disjoint_from_the_reserve(self):
        self.assertFalse({it["id"] for it in self.items} & self.dev.reserved_ids())

    def test_week_cache_never_sends_a_reserved_record(self):
        from nimbus import ingest
        todo, skipped = self.trial.week_samples(ingest.load_pack(), ["2026-01-19", "2026-08-10"])
        self.assertFalse({x["id"] for x in todo} & self.dev.reserved_ids())
        self.assertGreater(skipped, 0)          # the pilot week holds reserved records; the demo week holds none
        self.assertTrue(all(x["text"].strip() for x in todo))

    def test_smoke_subset_is_fixed(self):
        a = [it["id"] for it in self.trial.subset(self.items, "smoke")]
        self.assertEqual(a, [it["id"] for it in self.trial.subset(list(reversed(self.items)), "smoke")])
        self.assertLessEqual(len(a), 60)


class HeldWeekAndRollback(unittest.TestCase):
    """A fresh GigaChat database: the week whose sample has cached answers publishes with quotes, every other week is
    held and lists the records without an answer; switching back to the rules keeps editions and decisions."""
    WEEK = "2026-08-10"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.orig = (config.DB_PATH, config.CLASSIFIER, config.GIGACHAT_FROZEN, config.GIGACHAT_CACHE)
        config.DB_PATH = self.tmp / "g.sqlite3"
        config.GIGACHAT_FROZEN = frozen_config(self.tmp)
        config.GIGACHAT_CACHE = self.tmp / "cache.jsonl"
        cfg = json.loads(config.GIGACHAT_FROZEN.read_text(encoding="utf-8"))
        import dev_base
        rules = Classifier()
        for r in dev_base.weekly_samples(exclude=set()):
            if r["week"] != self.WEEK:
                continue
            res = rules.classify(r["text"])             # stand-in answers: rule spans as quotes
            tops = [(e.topic, r["text"][e.start:e.end]) for e in res.evidence if r["text"][e.start:e.end]]
            tops = list({t: (t, q) for t, q in tops}.values())
            resid = None if tops else (res.status if res.status in gc.RESIDUALS else "other_issue")
            gc.append_cache(cache_entry(cfg, r["text"], topics=tops, residual=resid), config.GIGACHAT_CACHE)

    def tearDown(self):
        config.DB_PATH, config.CLASSIFIER, config.GIGACHAT_FROZEN, config.GIGACHAT_CACHE = self.orig
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_cached_week_publishes_others_hold_and_rollback_keeps_everything(self):
        config.CLASSIFIER = "gigachat"
        c = build.ensure_db(log=lambda *_: None)
        snap = digest.latest_edition(c, self.WEEK)
        self.assertEqual(snap["status"], "published")
        other = digest.latest_edition(c, "2026-08-03")
        self.assertEqual(other["status"], "held")
        check = [x for x in json.loads(other["checks"]) if x["name"] == web.MODEL_CHECK][0]
        self.assertFalse(check["ok"])
        self.assertIn("no valid gigachat-minimal-", check["detail"])
        held_page = web.App(db_path=config.DB_PATH).digest_page("2026-08-03")
        self.assertIn("--retry-failed", held_page)          # the action names the model, not a missing export
        self.assertNotIn("obtain the missing export", held_page)
        row = c.execute("SELECT origin, span_start, span_end, matched, model FROM snapshot_assignment WHERE "
                        "snapshot_id=? AND origin='model' LIMIT 1", (snap["snapshot_id"],)).fetchone()
        self.assertTrue(row["model"].startswith("gigachat-"))
        app = web.App(db_path=config.DB_PATH)
        pick = c.execute("SELECT sa.topic, sm.source FROM snapshot_assignment sa JOIN snapshot_member sm ON "
                         "sm.snapshot_id=sa.snapshot_id AND sm.record_id=sa.record_id WHERE sa.snapshot_id=? "
                         "LIMIT 1", (snap["snapshot_id"],)).fetchone()
        page = app.topic_page(self.WEEK, pick["topic"], pick["source"], snap["edition"])
        self.assertIn("<mark>", page)
        self.assertIn("Candidate classifier", page)
        self.assertIn("offline replay", page)
        with c:
            c.execute("INSERT INTO decision(snapshot_id,week,edition,source,topic,decision,reason,lead,created_at) "
                      "VALUES(?,?,?,?,?,?,?,?,?)", (snap["snapshot_id"], self.WEEK, snap["edition"], "review",
                                                    "payment_stuck", "investigate", "t", "lead", "2026-12-08"))
        n_snap = c.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0]
        quotes = c.execute("SELECT COUNT(*) FROM snapshot_assignment").fetchone()[0]
        c.close()

        config.CLASSIFIER = "rules"                     # rollback
        c = build.ensure_db(log=lambda *_: None)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM snapshot").fetchone()[0], n_snap)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM snapshot_assignment").fetchone()[0], quotes)
        self.assertEqual(c.execute("SELECT COUNT(*) FROM decision").fetchone()[0], 1)
        self.assertFalse(c.execute("SELECT COUNT(*) FROM assignment WHERE model IS NOT NULL").fetchone()[0])
        c.close()


if __name__ == "__main__":
    unittest.main()
