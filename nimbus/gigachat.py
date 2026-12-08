"""GigaChat candidate: the request contract, the answer validator, the cache and an offline replay classifier.

CODEBOOK_V1_2_DECISION_RU.md, steps 3-4 and "Контракт GigaChat". Standard library only.

* What is sent: one record's cleaned text in its original language, as the user message, after a fixed system
  prompt (the codebook v1.2 instruction, optionally with labeled examples). No record ID, rating, Support tag,
  date, release or earlier classifier output. The record ID is joined to the answer locally. An empty text is
  answered `empty` locally and never sent.
* What comes back: JSON `{"topics": [{"id": ..., "quote": ...}], "residual": ...}` requested as structured output
  (`response_format` with a JSON schema). `validate` accepts it only if every ID is one of the four topics, no ID
  repeats, every quote occurs in the text that was sent, and an empty topic list carries exactly one residual
  status. Anything else, after a bounded number of attempts, is stored with its own status (`invalid` or
  `api_error`) and never read as "no topic".
* Cache: one JSON line per answer, keyed by the hashes of the text, codebook, schema and prompt, the model ID and
  the generation parameters. It keeps the validation result, quotes, token use, time and attempts.
* `GigaChatClient` talks to the API and is used only by `evaluation/gigachat_trial.py`. The app's candidate,
  `GigaChatClassifier`, never calls the API: it replays validated answers from the cache, offline, and gives a
  record without one the status `model_error`, which holds its weekly edition.
"""
from __future__ import annotations

import hashlib
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

from .classify import Classifier as RulesClassifier, Evidence, Result

MODELS = Path(__file__).resolve().parent / "models"
FROZEN = MODELS / "gigachat.json"               # the frozen candidate: model, prompt, schema, parameters, quality
CACHE = MODELS / "gigachat_cache.jsonl"         # validated answers, shared by the trial and the app's replay
TOPICS = ("payment_stuck", "home_navigation", "cashback_missing", "cashback_rules")
RESIDUALS = ("no_issue", "other_issue", "vague")
BASE_URL = "https://api.giga.chat/v1"
OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
USER_AGENT = "nimbus-prototype"                 # api.giga.chat answers 403 without a User-Agent
MAX_ATTEMPTS = 3
DEFAULT_PARAMS = {"temperature": 0.1, "max_tokens": 512}

SCHEMA = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "description": "every priority topic the message gives its own evidence for; empty if none",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string",
                           "description": "exactly one of: payment_stuck, home_navigation, cashback_missing, "
                                          "cashback_rules; never a residual status; each id at most once"},
                    "quote": {"type": "string",
                              "description": "the passage of the message that states this problem, copied exactly "
                                             "as written"},
                },
                "required": ["id", "quote"],
                "additionalProperties": False,
            },
        },
        "residual": {"type": "string",
                     "description": "only when topics is empty: no_issue, other_issue or vague; otherwise empty"},
    },
    "required": ["topics", "residual"],
    "additionalProperties": False,
}

INSTRUCTION = """You label one customer message for Nimbus, a mobile banking app (store reviews and support chats). \
Read only the message. Do not infer a topic from the tone or from a release the customer mentions.

Assign every priority topic for which the message itself gives evidence: zero, one or several. Each assigned topic \
needs its own quote: a short passage copied character for character from the message that states that problem. \
If no topic applies, give exactly one residual status.

Topics (codebook v1.2):
- payment_stuck: an in-app payment or purchase (bills, a named biller, QR, Scan & Pay, QuickPay, parking, fuel, \
top-ups) hung, froze, stayed pending or processing, did not complete, or its status stayed unclear. Also: the confirm \
button hanging while paying; money taken while the payment shows pending; charged twice because the first payment \
looked frozen; asking for confirmation that a payment went through; the payee says it never arrived, or it took hours \
or days to arrive; a failed payment whose money was taken or is held; a named payment that hung and "went through in \
the end"; a payment that came back only after days or weeks. Not: transfers between people or to bank accounts; \
pending verification; pending cashback or bonuses; the app freezing at start-up with no payment; a payment rejected \
with no hang, no pending state and no money taken or held; an ordinary refund with no delay; "it went through in the \
end" with no payment named; "payments are broken" with no detail.
- home_navigation: the customer cannot find, or struggles to reach, a feature, button, service or screen; something \
moved, vanished or was renamed; things are buried deeper in menus; search is now the only way to reach something; \
the new home screen, menu or layout is confusing, a maze or cluttered (banners, stories, look-alike icons); a familiar \
item disappeared from Home (saved billers, recent searches, a shortcut); a request to bring the old layout back; a \
question where a feature, tab or menu has gone. Not: blaming the redesign for some other fault; search quality; \
customisation wishes and how-to questions; a generic question where to download a receipt or statement (a receipt \
counts only when the message says that feature went missing or became hard to reach on the new Home or menu); taste \
about the look alone.
- cashback_missing: cashback the customer expected for a purchase, partner offer or campaign was not credited, is \
late, stays pending "forever", or did not double in a double-cashback promotion. A question about when pending \
cashback is paid counts only with explicit evidence of a shortfall or a delay in the same message (an amount less \
than promised, "still not paid after 3 weeks"); frustration alone is not that evidence. Not: referral, invite or \
welcome bonuses; cashback that is lower because of the programme's rules (that is cashback_rules).
- cashback_rules: a complaint about the cashback programme's rules or their change: lower caps, fewer or useless \
categories, lower rates, categories removed, the programme renamed or downgraded (Nimbus Plus), rules changed \
quietly, cashback cut or much lower than usual for the same spending, wanting the old conditions back, feeling \
cheated by the new rules. Clear sarcasm counts. Not: wishes for new categories; neutral questions about the rules; \
"Scam" or "Cheated." alone; hidden fees.
Both cashback topics are assigned only when the message supports each one separately: an under-credited purchase \
for cashback_missing, and worse terms for cashback_rules.

Boundaries that are easy to get wrong:
- Cashback that was paid but is smaller than usual or than before for the same spending ("Got $2.30 cashback \
instead of the usual $16.73", "cashback came to $5 this month", "less cashback") is cashback_rules only. It is \
cashback_missing only when a specific purchase, offer or campaign was not credited at all or is late.
- "That is $X less than I was promised" adds no topic by itself: it only supports the complaint it follows.
- A payment that was declined or failed, with no hang, no pending state and no money taken or held, is other_issue. \
A plan, subscription or purchase charged twice is payment_stuck only when the first payment looked frozen.
- Restarting the app to see whether a payment went through is evidence for payment_stuck, not home_navigation. \
Wanting to pay or to do something is not home_navigation unless the customer cannot find or reach it.

Residual statuses, only when no topic applies:
- no_issue: no problem is stated: praise, thanks, neutral remarks, emoji, feature wishes, how-to or information \
questions.
- other_issue: a concrete problem outside the four topics (a blocked card, a delayed transfer, pending verification, \
a crash at start-up, a referral bonus, fees).
- vague: unhappy, but too little detail to name the issue ("Bad", "Scam", "Nothing works", "Payments are broken as \
usual").

A resolved problem still counts. Negated or praising statements ("payments never get stuck") do not. A question \
that reports a problem counts; a question about how something works does not.

Output rules:
- A topic id is one of the four topic IDs above. no_issue, other_issue and vague are never topics: they go only in \
residual, and then topics is empty. Other problems in a message that has a topic are not recorded at all.
- Use each topic id at most once. If several passages support it, quote the clearest one.
- Copy the quote exactly as it is written in the message: the same words, spelling, letter case and punctuation. \
Do not translate, paraphrase or join separate passages; one sentence or less is enough.

Answer with JSON only. With topics: {"topics": [{"id": "payment_stuck", "quote": "My bill payment is still \
pending"}], "residual": ""}. Without: {"topics": [], "residual": "no_issue"}."""


def sha256(data) -> str:
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


SCHEMA_SHA256 = sha256(json.dumps(SCHEMA, sort_keys=True))

# A retry after an answer that fails validation sends that answer back with the validator's reason, so the model
# corrects its own output instead of repeating it (at temperature 0.1 a plain retry mostly returns the same answer).
REPAIR = ("Your answer is not valid: {reason}. Answer again for the same message, following the output rules: each "
          "topic id at most once with one quote; only the four topic ids in topics (other problems are not "
          "recorded; a residual status goes only in residual, with topics empty); every quote copied exactly from "
          "the message. JSON only.")
REPAIR_SHA256 = sha256(REPAIR)


def system_prompt(examples: list | None = None) -> str:
    """The instruction, plus labeled examples for the 'examples' variant (records from a training part only)."""
    if not examples:
        return INSTRUCTION
    lines = ["", "", "Labeled examples (codebook v1.2):"]
    for n, ex in enumerate(examples, 1):
        text = " ".join(ex["text"].split())
        lines.append(f'{n}. Message: "{text[:500]}"')
        lines.append(f"   Topics: {', '.join(sorted(ex['topics'])) or 'none'}; residual: {ex['residual'] or 'none'}")
    return INSTRUCTION + "\n".join(lines)


def request_body(text: str, system: str, model: str, params: dict, repair: tuple | None = None) -> dict:
    """The whole request: the system prompt and the record's text, nothing else. On a repair retry, also the
    model's own invalid answer and the validator's reason (repair = (answer, reason))."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": text}]
    if repair:
        messages += [{"role": "assistant", "content": repair[0]},
                     {"role": "user", "content": REPAIR.format(reason=repair[1])}]
    return {"model": model, "messages": messages,
            "response_format": {"type": "json_schema", "schema": SCHEMA, "strict": True},
            **params}


def cache_key(text: str, codebook_sha256: str, prompt_sha256: str, model: str, params: dict,
              schema_sha256: str = SCHEMA_SHA256) -> str:
    return sha256(json.dumps({"text": sha256(text), "codebook": codebook_sha256, "schema": schema_sha256,
                              "prompt": prompt_sha256, "model": model, "params": params}, sort_keys=True))


# ---------------------------------------------------------------- validation
def locate(quote: str, text: str):
    """(start, end) of the quote in the text: exact, then without surrounding quote marks, then with any run of
    whitespace matching any other. Case and wording must match."""
    for q in (quote, quote.strip().strip("\"'“”«»„").strip()):
        if q and q in text:
            i = text.index(q)
            return i, i + len(q)
    words = quote.strip().strip("\"'“”«»„").split()
    if words:
        m = re.search(r"\s+".join(re.escape(w) for w in words), text)
        if m:
            return m.start(), m.end()
    return None


def validate(content: str, text: str):
    """(answer, None) for a valid answer to `text`, else (None, reason)."""
    try:
        obj = json.loads(content)
    except (TypeError, ValueError):
        return None, "not JSON"
    if not isinstance(obj, dict) or not isinstance(obj.get("topics"), list):
        return None, "no topics list"
    topics, seen = [], set()
    for it in obj["topics"]:
        if not isinstance(it, dict):
            return None, "a topic entry is not an object"
        tid, quote = it.get("id"), it.get("quote")
        if tid not in TOPICS:
            return None, f"unknown topic id {tid!r}"
        if tid in seen:
            return None, f"duplicate topic {tid}"
        if not isinstance(quote, str) or not quote.strip():
            return None, f"{tid}: empty quote"
        span = locate(quote, text)
        if span is None:
            return None, f"{tid}: quote not found in the text"
        seen.add(tid)
        topics.append({"id": tid, "quote": text[span[0]:span[1]], "start": span[0], "end": span[1]})
    residual = obj.get("residual")
    residual = None if residual in (None, "", "null", "none") else residual
    if not topics and residual not in RESIDUALS:
        return None, f"no topic and no valid residual status ({residual!r})"
    return {"topics": topics, "residual": None if topics else residual}, None


# ---------------------------------------------------------------- API client
class ApiError(Exception):
    def __init__(self, code: int, message: str, retryable: bool = False):
        super().__init__(f"HTTP {code}: {message}" if code else message)
        self.code, self.message, self.retryable = code, message, retryable


class BudgetExhausted(ApiError):
    """402: the account's tokens are used up. The run stops; nothing is retried."""


def _message(body: bytes) -> str:
    try:
        d = json.loads(body)
        return str(d.get("message") or d)[:200]
    except (TypeError, ValueError):
        return body[:200].decode("utf-8", "replace")


def urllib_transport(ca_file: str | None = None):
    ctx = ssl.create_default_context(cafile=ca_file) if ca_file else ssl.create_default_context()

    def send(method: str, url: str, headers: dict, body: bytes | None, timeout: float):
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError, ssl.SSLError) as exc:
            msg = str(getattr(exc, "reason", exc))
            if "CERTIFICATE_VERIFY_FAILED" in msg:
                raise ApiError(0, "TLS certificate not trusted: set GIGACHAT_CA_FILE to the Russian Trusted Root CA "
                                  "file (https://www.gosuslugi.ru/crt)", retryable=False)
            raise ApiError(0, f"network: {msg}", retryable=True)
    return send


class GigaChatClient:
    """OAuth token, model list and chat completions. The authorization key is read by the caller from the
    environment and never written anywhere."""

    def __init__(self, credentials: str, scope: str = "GIGACHAT_API_PERS", base_url: str = BASE_URL,
                 oauth_url: str = OAUTH_URL, ca_file: str | None = None, timeout: float = 60, transport=None):
        if not credentials:
            raise ValueError("no GigaChat authorization key")
        self._credentials, self.scope = credentials, scope
        self.base_url, self.oauth_url, self.timeout = base_url.rstrip("/"), oauth_url, timeout
        self.send = transport or urllib_transport(ca_file)
        self._token, self._expires = None, 0.0

    def token(self) -> str:
        if self._token and time.time() < self._expires - 60:
            return self._token
        st, body = self.send("POST", self.oauth_url, {
            "Authorization": f"Basic {self._credentials}", "RqUID": str(uuid.uuid4()),
            "Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json",
            "User-Agent": USER_AGENT}, urllib.parse.urlencode({"scope": self.scope}).encode(), self.timeout)
        if st != 200:
            raise ApiError(st, f"token: {_message(body)}", retryable=st == 429 or st >= 500)
        d = json.loads(body)
        exp = float(d.get("expires_at") or 0)
        exp = exp / 1000 if exp > 1e12 else exp            # milliseconds or seconds since the epoch
        self._token = d["access_token"]
        self._expires = min(exp or float("inf"), time.time() + 30 * 60)   # documented lifetime: 30 minutes
        return self._token

    def _call(self, method: str, path: str, payload: dict | None = None) -> dict:
        for refresh in (False, True):
            headers = {"Authorization": f"Bearer {self.token()}", "Accept": "application/json",
                       "User-Agent": USER_AGENT}
            data = None
            if payload is not None:
                headers["Content-Type"] = "application/json"
                data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            st, body = self.send(method, self.base_url + path, headers, data, self.timeout)
            if st == 200:
                return json.loads(body)
            if st == 401 and not refresh:                   # token expired: refresh once
                self._token = None
                continue
            if st == 402:
                raise BudgetExhausted(st, _message(body))
            raise ApiError(st, _message(body), retryable=st == 429 or st >= 500)
        raise ApiError(401, "unauthorized after refreshing the token")

    def models(self) -> list:
        d = self._call("GET", "/models")
        items = d.get("data", d) if isinstance(d, dict) else d
        return [m.get("id") if isinstance(m, dict) else m for m in items]

    def chat(self, body: dict) -> dict:
        return self._call("POST", "/chat/completions", body)


def ask(client, text: str, system: str, model: str, params: dict, max_attempts: int = MAX_ATTEMPTS,
        sleep=time.sleep) -> dict:
    """One record, at most `max_attempts` requests. Returns the cache entry's answer fields."""
    errors, usage, raw, reported = [], {}, None, None
    attempts, seconds = 0, 0.0
    first = body = request_body(text, system, model, params)
    while attempts < max_attempts:
        attempts += 1
        t0 = time.monotonic()
        try:
            resp = client.chat(body)
        except BudgetExhausted:
            raise
        except ApiError as exc:
            seconds += time.monotonic() - t0
            errors.append(str(exc))
            if not exc.retryable:
                break
            sleep(min(30, 2 ** attempts))
            continue
        seconds += time.monotonic() - t0
        reported = resp.get("model") or reported
        for k, v in (resp.get("usage") or {}).items():
            if isinstance(v, (int, float)):
                usage[k] = usage.get(k, 0) + v
        try:
            choice = resp["choices"][0]
            raw = choice["message"].get("content")
            finish = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError, AttributeError):
            errors.append("response without choices[0].message")
            continue
        answer, err = validate(raw, text)
        if answer:
            return {"status": "ok", "answer": answer, "raw": raw, "errors": errors, "attempts": attempts,
                    "usage": usage, "seconds": round(seconds, 3), "model_reported": reported,
                    "repair_sha256": REPAIR_SHA256}
        errors.append(f"{err} (finish_reason {finish})")
        body = (request_body(text, system, model, params, repair=(raw, err))
                if isinstance(raw, str) and raw.strip() else first)
    return {"status": "invalid" if raw is not None else "api_error", "answer": None, "raw": raw, "errors": errors,
            "attempts": attempts, "usage": usage, "seconds": round(seconds, 3), "model_reported": reported,
            "repair_sha256": REPAIR_SHA256}


# ---------------------------------------------------------------- cache
def load_cache(path: Path = CACHE) -> dict:
    """key -> entry; a later line for the same key wins."""
    out = {}
    if Path(path).exists():
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    e = json.loads(line)
                    out[e["key"]] = e
    return out


def append_cache(entry: dict, path: Path = CACHE) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
        f.flush()


# ---------------------------------------------------------------- the app's candidate: offline replay
@dataclass
class QuoteEvidence(Evidence):
    """A topic assigned by the language model: the quote it gave, located in the text, and the model version."""
    model: str = ""
    score: float = None
    threshold: float = None
    features: list = None


class GigaChatClassifier:
    """Replays validated GigaChat answers for the frozen prompt from the cache. Never calls the API."""
    kind = "gigachat"
    uses_source = False
    needs_answers = True            # a sampled record without a valid answer holds its weekly edition
    mode = "offline replay of cached answers"

    def __init__(self, frozen: Path = FROZEN, cache: Path = CACHE, rules: RulesClassifier | None = None):
        raw = Path(frozen).read_bytes()
        self.config = json.loads(raw)
        self.frozen_sha256 = sha256(raw)
        cfg = self.config
        assert cfg["schema_sha256"] == SCHEMA_SHA256, "the frozen candidate used another answer schema"
        assert sha256(cfg["system_prompt"]) == cfg["prompt_sha256"], "frozen prompt does not match its hash"
        assert cfg.get("repair_sha256", REPAIR_SHA256) == REPAIR_SHA256, "the frozen candidate used another repair turn"
        self.version = f"gigachat-{cfg['variant']}-{cfg['prompt_sha256'][:8]}"
        self.rules = rules or RulesClassifier()
        self.taxonomy, self.topics, self.topic_ids = self.rules.taxonomy, self.rules.topics, self.rules.topic_ids
        assert tuple(self.topic_ids) == TOPICS, "taxonomy topics differ from the GigaChat contract"
        self.cache_path = Path(cache)
        self.cache = load_cache(cache)
        self.quality = cfg.get("quality")

    def key(self, text: str) -> str:
        c = self.config
        return cache_key(text, c["codebook_sha256"], c["prompt_sha256"], c["model"], c["params"])

    def classify(self, text: str, source: str | None = None) -> Result:
        if not (text or "").strip():
            return Result(status="empty")
        e = self.cache.get(self.key(text))
        if not e or e["status"] != "ok":
            return Result(status="model_error")
        ans = e["answer"]
        if ans["topics"]:
            return Result(status="topic", evidence=[
                QuoteEvidence(t["id"], f"gigachat:{self.config['prompt_sha256'][:8]}", t["start"], t["end"],
                              t["quote"], model=self.version) for t in ans["topics"]])
        return Result(status=ans["residual"])
