"""Read the Nimbus pack ZIP directly, validate, repair or quarantine, deduplicate, join releases.

Rule of thumb used throughout:
  * a row that cannot be placed in time or identified is QUARANTINED with a reason;
  * a bad individual field (rating, store, version, category) is set to NULL or normalised,
    and the repair is written to the record's `issues` column, so the text stays usable.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import hashlib
import html
import io
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from . import config

ISO_TS = re.compile(r"^(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d):(\d\d)$")
# 217 reviews use DD.MM.YYYY HH:MM. They fill exactly the 4-12 Nov 2024 gap in the ISO rows,
# which settles the day/month order (see evaluation/data_quality.md).
DMY_TS = re.compile(r"^(\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)$")
VERSION = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")
BR = re.compile(r"<br\s*/?>", re.I)


@dataclass
class Batch:
    file: str
    sha256: str
    rows_read: int = 0
    rows_loaded: int = 0
    rows_quarantined: int = 0
    rows_duplicate: int = 0
    rows_repaired: int = 0
    cutoff: str | None = None
    source: str = ""
    coverage_start: str = ""     # declared coverage [start, end), ISO datetimes
    coverage_end: str = ""


@dataclass
class Pack:
    records: list = field(default_factory=list)       # normalised dicts
    quarantine: list = field(default_factory=list)    # (source, record_id, reason, raw)
    batches: list = field(default_factory=list)
    releases: list = field(default_factory=list)
    teams: list = field(default_factory=list)
    support_daily: list = field(default_factory=list)
    rating_daily: list = field(default_factory=list)
    pack_sha256: str = ""


def _read_member(zf: zipfile.ZipFile, name: str) -> tuple[list[dict], str]:
    raw = zf.read(config.PACK_PREFIX + name)
    digest = hashlib.sha256(raw).hexdigest()
    if name.endswith(".gz"):
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8")
    return list(csv.DictReader(io.StringIO(text, newline=""))), digest


def parse_ts(value: str) -> tuple[dt.datetime | None, str | None]:
    """Return (timestamp, repair_note). (None, reason) when unusable."""
    v = (value or "").strip()
    m = ISO_TS.match(v)
    if m:
        return dt.datetime(*map(int, m.groups())), None
    m = DMY_TS.match(v)
    if m:
        d, mo, y, h, mi = map(int, m.groups())
        return dt.datetime(y, mo, d, h, mi), "timestamp DD.MM.YYYY repaired"
    return None, ("missing timestamp" if not v else f"unparseable timestamp {v!r}")


def clean_text(raw: str) -> str:
    return BR.sub("\n", html.unescape(raw or "")).strip()


def normalise_version(raw: str) -> tuple[str | None, str | None]:
    v = (raw or "").strip()
    if not v:
        return None, None
    if v.lower() == "unknown":
        return None, "version 'unknown'"
    m = VERSION.search(v)
    if not m:
        return None, f"unparseable version {v!r}"
    major, minor, patch = m.group(1), m.group(2), m.group(3) or "0"
    norm = f"{major}.{minor}.{patch}"
    return norm, (None if norm == v else f"version {v!r} normalised to {norm}")


def load_pack(zip_path: Path = config.PACK_ZIP) -> Pack:
    pack = Pack()
    pack.pack_sha256 = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    with zipfile.ZipFile(zip_path) as zf:
        releases, _ = _read_member(zf, "releases.csv")
        pack.releases = [{k: (r[k] or "").strip() for k in r} for r in releases]
        by_version = {}
        for r in pack.releases:
            by_version.setdefault(r["version"], r["release_id"])
        pack.teams, _ = _read_member(zf, "teams.csv")
        pack.support_daily, _ = _read_member(zf, "support_daily_by_category.csv")
        pack.rating_daily, _ = _read_member(zf, "rating_daily.csv")

        for source, member, id_col, ts_col in (
            ("review", "store_reviews.csv.gz", "review_id", "posted_at"),
            ("chat", "support_chats_sample.csv.gz", "chat_id", "started_at"),
        ):
            rows, digest = _read_member(zf, member)
            d0, d1 = config.FEED_DECLARED[source]
            batch = Batch(file=member, sha256=digest, rows_read=len(rows), source=source,
                          coverage_start=f"{d0.isoformat()} 00:00:00",
                          coverage_end=f"{(d1 + dt.timedelta(days=1)).isoformat()} 00:00:00")
            seen: dict[str, dict] = {}
            cutoff = None
            for row in rows:
                rid = (row.get(id_col) or "").strip()
                if not rid:
                    pack.quarantine.append((source, "", "missing id", repr(row)))
                    batch.rows_quarantined += 1
                    continue
                if rid in seen:
                    batch.rows_duplicate += 1
                    if seen[rid] != row:   # same id, different content: keep first, park the other
                        pack.quarantine.append((source, rid, "conflicting duplicate id", repr(row)))
                        batch.rows_quarantined += 1
                    continue
                seen[rid] = row
                ts, note = parse_ts(row.get(ts_col, ""))
                if ts is None:
                    pack.quarantine.append((source, rid, note, repr(row)))
                    batch.rows_quarantined += 1
                    continue
                issues = [note] if note else []
                rec = {
                    "record_id": rid, "source": source,
                    "ts": ts.isoformat(sep=" "), "day": ts.date().isoformat(),
                    "week": config.week_start(ts.date()).isoformat(),
                    "text_raw": row.get("text") or "", "text": clean_text(row.get("text") or ""),
                    "rating": None, "store": None, "platform": None, "channel": None,
                    "app_version": None, "release_id": None, "version_status": None,
                    "category_l1": None, "category_l2": None, "helpful_votes": None,
                }
                if rec["text"] != rec["text_raw"].strip():
                    issues.append("HTML entities/line breaks decoded")
                if source == "review":
                    store = (row.get("store") or "").strip().lower()
                    if store in ("orchard", "galaxia"):
                        rec["store"] = rec["platform"] = store
                        if store != row.get("store"):
                            issues.append(f"store {row.get('store')!r} normalised")
                    else:
                        issues.append(f"invalid store {row.get('store')!r}")
                    try:
                        rating = float((row.get("rating") or "").strip())
                        if rating.is_integer() and 1 <= rating <= 5:
                            rec["rating"] = int(rating)
                            if row["rating"].strip() != str(int(rating)):
                                issues.append(f"rating {row['rating']!r} normalised")
                        else:
                            issues.append(f"rating {row.get('rating')!r} out of range")
                    except ValueError:
                        issues.append(f"rating {row.get('rating')!r} missing")
                    try:
                        rec["helpful_votes"] = int(row.get("helpful_votes") or 0)
                    except ValueError:
                        issues.append("helpful_votes unparseable")
                else:
                    rec["platform"] = (row.get("platform") or "").strip().lower() or None
                    rec["channel"] = (row.get("channel") or "").strip() or None
                    rec["category_l1"] = (row.get("category_l1") or "").strip() or None
                    rec["category_l2"] = (row.get("category_l2") or "").strip() or None
                    if not rec["category_l1"]:
                        issues.append("Support category missing")
                version, vnote = normalise_version(row.get("app_version", ""))
                if vnote:
                    issues.append(vnote)
                rec["app_version"] = version
                if version is None:
                    rec["version_status"] = ("web chat: no app version" if rec["channel"] == "web"
                                             else "missing or invalid version")
                elif version in by_version:
                    rec["release_id"] = by_version[version]
                    rec["version_status"] = "matched"
                else:
                    rec["version_status"] = "version not in release calendar"
                rec["issues"] = "; ".join(issues) or None
                if issues and any(not i.startswith("HTML") for i in issues):
                    batch.rows_repaired += 1
                pack.records.append(rec)
                batch.rows_loaded += 1
                cutoff = max(cutoff, rec["ts"]) if cutoff else rec["ts"]
            batch.cutoff = cutoff
            pack.batches.append(batch)
    return pack


def store_pack(conn, pack: Pack) -> None:
    """Write the pack into SQLite in one transaction. Idempotent: re-importing replaces rows."""
    now = dt.datetime.now().isoformat(timespec="seconds")
    with conn:
        conn.execute("DELETE FROM record")
        conn.execute("DELETE FROM quarantine")
        conn.execute("DELETE FROM import_batch")
        conn.execute("DELETE FROM release")
        conn.execute("DELETE FROM team")
        conn.execute("DELETE FROM support_daily")
        conn.execute("DELETE FROM rating_daily")
        batch_ids = {}
        for b in pack.batches:
            cur = conn.execute(
                "INSERT INTO import_batch(file,sha256,imported_at,rows_read,rows_loaded,rows_quarantined,"
                "rows_duplicate,rows_repaired,cutoff,source,coverage_start,coverage_end,coverage_declared_by) "
                "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (b.file, b.sha256, now, b.rows_read, b.rows_loaded, b.rows_quarantined,
                 b.rows_duplicate, b.rows_repaired, b.cutoff, b.source, b.coverage_start, b.coverage_end,
                 "data pack README (one window per file)"))
            batch_ids[b.source] = cur.lastrowid
        cols = ["record_id", "source", "ts", "day", "week", "text", "text_raw", "rating", "store",
                "platform", "channel", "app_version", "release_id", "version_status", "category_l1",
                "category_l2", "helpful_votes", "issues"]
        conn.executemany(
            f"INSERT INTO record({','.join(cols)},batch_id) VALUES({','.join('?' * (len(cols) + 1))})",
            [tuple(r[c] for c in cols) + (batch_ids[r["source"]],) for r in pack.records])
        conn.executemany("INSERT INTO quarantine(batch_id,source,record_id,reason,raw) VALUES(?,?,?,?,?)",
                         [(batch_ids[s], s, rid, why, raw) for s, rid, why, raw in pack.quarantine])
        conn.executemany("INSERT INTO release(release_id,version,date,type,notes) VALUES(?,?,?,?,?)",
                         [(r["release_id"], r["version"], r["date"], r["type"], r["notes"])
                          for r in pack.releases])
        conn.executemany("INSERT INTO team(team,owns) VALUES(?,?)",
                         [(t["team"], t["owns"]) for t in pack.teams])
        conn.executemany("INSERT INTO support_daily VALUES(?,?,?,?)",
                         [(r["date"], r["category_l1"], r["category_l2"], int(r["chats"]))
                          for r in pack.support_daily])
        conn.executemany("INSERT INTO rating_daily VALUES(?,?,?,?)",
                         [(r["date"], r["store"], int(r["ratings_count"]), float(r["avg_rating"]))
                          for r in pack.rating_daily])
