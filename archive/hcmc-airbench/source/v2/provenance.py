"""Append-only, endpoint-scoped evidence for availability and content revisions."""

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import sqlite3
from tempfile import NamedTemporaryFile

from v2.common import now

PIPELINE_VERSION = "v2-provenance-1"
OUTCOMES = {"received", "confirmed_unavailable", "pending", "unauthorized", "transport_error",
            "invalid_response", "request_rejected", "old_observation", "cached_without_poll"}


def stamp(value):
    t = datetime.fromisoformat(value) if isinstance(value, str) else value
    if t.tzinfo is None:
        raise ValueError("Evidence time must have an explicit timezone")
    return t.astimezone(timezone.utc).isoformat(timespec="microseconds")


@dataclass(frozen=True)
class Check:
    source: str
    endpoint: str
    subject: str
    outcome: str
    started_at: str
    completed_at: str
    http_status: int | None = None
    model_init: str | None = None
    valid_time: str | None = None
    reported_model_version: str | None = None
    last_modified: str | None = None
    etag: str | None = None
    receipt_scope: str = "endpoint_object"
    coverage_note: str | None = None
    provider_job_id: str | None = None
    payload: bytes | None = None
    response_sha256: str | None = None


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS availability_check(
       check_id INTEGER PRIMARY KEY, source TEXT NOT NULL, endpoint TEXT NOT NULL, subject TEXT NOT NULL,
       outcome TEXT NOT NULL, started_at_utc TEXT NOT NULL, completed_at_utc TEXT NOT NULL,
       http_status INTEGER, model_init_time_utc TEXT, valid_time_utc TEXT, source_model_version TEXT,
       archive_last_modified TEXT, etag TEXT, receipt_scope TEXT NOT NULL, coverage_note TEXT,
       provider_job_id TEXT, content_sha256 TEXT, response_sha256 TEXT, bytes INTEGER,
       blob_path TEXT, pipeline_version TEXT NOT NULL, recorded_at_utc TEXT NOT NULL,
       CHECK(started_at_utc <= completed_at_utc));
    CREATE TABLE IF NOT EXISTS revision(
       source TEXT NOT NULL, endpoint TEXT NOT NULL, subject TEXT NOT NULL, revision_number INTEGER NOT NULL,
       check_id INTEGER NOT NULL UNIQUE REFERENCES availability_check(check_id),
       content_sha256 TEXT NOT NULL, first_observed_receipt_time_utc TEXT NOT NULL,
       collection_time_utc TEXT NOT NULL, last_valid_unsuccessful_at_utc TEXT,
       preceding_different_revision_seen_at_utc TEXT,
       PRIMARY KEY(source, endpoint, subject, revision_number),
       CHECK(last_valid_unsuccessful_at_utc IS NULL OR last_valid_unsuccessful_at_utc <= first_observed_receipt_time_utc));
    CREATE INDEX IF NOT EXISTS checks_scope ON availability_check(source, endpoint, subject, completed_at_utc);
    """)
    for tab in ("availability_check", "revision"):
        for verb in ("UPDATE", "DELETE"):
            con.execute(f"""CREATE TRIGGER IF NOT EXISTS {tab}_{verb.lower()}_denied BEFORE {verb} ON {tab}
                            BEGIN SELECT RAISE(ABORT,'append-only evidence'); END""")
    return con


def persist(root, data):
    digest = hashlib.sha256(data).hexdigest()
    rel = Path("blobs") / digest[:2] / digest
    file = root / rel
    if file.is_file():
        if hashlib.sha256(file.read_bytes()).hexdigest() != digest:
            raise ValueError("A stored payload failed checksum validation")
    else:
        file.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=file.parent, prefix=".blob-", delete=False) as tmp:
            staged = Path(tmp.name)
            tmp.write(data)
        staged.replace(file)
    return digest, rel.as_posix()


def record(con, root, check):
    if check.outcome not in OUTCOMES or (check.payload is not None) != (check.outcome == "received"):
        raise ValueError("Outcome and evidence payload are inconsistent")
    started, ended = stamp(check.started_at), stamp(check.completed_at)
    init = stamp(check.model_init) if check.model_init else None
    valid = stamp(check.valid_time) if check.valid_time else None
    assert started <= ended and (not init or not valid or init <= valid)
    digest, blob = persist(root, check.payload) if check.payload is not None else (None, None)
    scope = check.source, check.endpoint, check.subject
    with con:
        con.execute("BEGIN IMMEDIATE")
        prior = con.execute("""SELECT revision_number, content_sha256, first_observed_receipt_time_utc FROM revision
                               WHERE source=? AND endpoint=? AND subject=? ORDER BY revision_number DESC LIMIT 1""",
                            scope).fetchone()
        latest = con.execute("""SELECT MAX(completed_at_utc) FROM availability_check
                                WHERE source=? AND endpoint=? AND subject=?""",scope).fetchone()[0]
        note = check.coverage_note
        if latest and ended < latest:
            note = (note or "") + " out-of-order ledger append; preserved as a check only"
        cursor = con.execute("""INSERT INTO availability_check(
           source,endpoint,subject,outcome,started_at_utc,completed_at_utc,http_status,model_init_time_utc,
           valid_time_utc,source_model_version,archive_last_modified,etag,receipt_scope,coverage_note,
           provider_job_id,content_sha256,response_sha256,bytes,blob_path,pipeline_version,recorded_at_utc)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
           (*scope, check.outcome, started, ended, check.http_status, init, valid, check.reported_model_version,
            check.last_modified, check.etag, check.receipt_scope, note, check.provider_job_id, digest,
            check.response_sha256, len(check.payload) if digest else None, blob, PIPELINE_VERSION, stamp(now())))
        check_id = cursor.lastrowid
        if digest is None or (prior and prior["content_sha256"] == digest) or (latest and ended < latest):
            return check_id
        after = prior["first_observed_receipt_time_utc"] if prior else ""
        absent = con.execute("""SELECT MAX(completed_at_utc) FROM availability_check
                                WHERE source=? AND endpoint=? AND subject=? AND outcome='confirmed_unavailable'
                                  AND completed_at_utc>? AND completed_at_utc<=?""", (*scope, after, ended)).fetchone()[0]
        previous = con.execute("""SELECT MAX(completed_at_utc) FROM availability_check
                                  WHERE source=? AND endpoint=? AND subject=? AND content_sha256=?
                                    AND outcome='received' AND check_id<?""",
                               (*scope, prior["content_sha256"], check_id)).fetchone()[0] if prior else None
        revision = prior["revision_number"]+1 if prior else 1
        con.execute("INSERT INTO revision VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (*scope, revision, check_id, digest, ended, ended, absent, previous))
        return check_id


def verify(con, root):
    assert con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert not con.execute("PRAGMA foreign_key_check").fetchall()
    for row in con.execute("SELECT DISTINCT blob_path,content_sha256,bytes FROM availability_check WHERE blob_path IS NOT NULL"):
        file = root / row["blob_path"]
        assert file.stat().st_size == row["bytes"] and hashlib.sha256(file.read_bytes()).hexdigest() == row["content_sha256"]
    dangling = con.execute("""SELECT COUNT(*) FROM revision AS r JOIN availability_check AS a USING(check_id)
                              WHERE r.content_sha256 != a.content_sha256 OR a.outcome!='received'
                                OR r.collection_time_utc!=a.completed_at_utc""").fetchone()[0]
    assert dangling == 0
