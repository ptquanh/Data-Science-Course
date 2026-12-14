"""Read deployment evidence without registering a task, fetching data, or issuing predictions."""

from contextlib import closing
from datetime import timedelta
import json
import os
from pathlib import Path
import sqlite3
import subprocess

from v1_common import json_file, sha256
from v11_collector import FROZEN, LIVE, P, PROTOCOL, dt, utc, warmup_status
from v12_release import WORK

TASK_QUERY = """
$task = Get-ScheduledTask -TaskName 'HCMC-AirBench-V1.1-Collector' -ErrorAction SilentlyContinue
if (!$task) { @{state='Not registered'} | ConvertTo-Json -Compress; exit }
$info = Get-ScheduledTaskInfo -TaskName $task.TaskName
@{state=$task.State.ToString(); logon_type=$task.Principal.LogonType.ToString();
  repetition=$task.Triggers[0].Repetition.Interval; multiple_instances=$task.Settings.MultipleInstances.ToString();
  start_when_available=$task.Settings.StartWhenAvailable; last_result=$info.LastTaskResult;
  action_paths_exist=((Test-Path -LiteralPath $task.Actions[0].Execute) -and
                      (Test-Path -LiteralPath $task.Actions[0].WorkingDirectory))} | ConvertTo-Json -Compress
"""


def ledger_status(path, now):
    if not path.is_file():
        return {"exists": False, "warmup": {"state": "no_ledger", "qualified": False}, "prospective_rows": 0}
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
        assert integrity == "ok" and not conn.execute("PRAGMA foreign_key_check").fetchall()
        triggers = {name for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
        assert {f"{table}_{action}_denied" for table in ("heartbeat", "receipts", "predictions")
                for action in ("update", "delete")} <= triggers
        counts = dict(conn.execute("SELECT event, COUNT(*) FROM heartbeat GROUP BY event"))
        receipts = dict(conn.execute("SELECT source, COUNT(*) FROM receipts GROUP BY source"))
        phases = dict(conn.execute("SELECT phase, COUNT(*) FROM predictions GROUP BY phase"))
        latest = conn.execute("SELECT MAX(utc) FROM heartbeat WHERE event='finish'").fetchone()[0]
        assert not conn.execute(
            "SELECT 1 FROM predictions WHERE julianday(decision_time_utc) >= julianday(valid_time_utc) LIMIT 1"
        ).fetchone()
        return dict(exists=True, integrity=integrity, heartbeats=counts, receipts=receipts,
                    phases=phases, latest_completed_poll=latest, append_only_triggers=True,
                    warmup=warmup_status(conn, now), prospective_rows=phases.get("prospective_candidate", 0))


def inspect(path=LIVE / "ledger.sqlite"):
    now = utc()
    start, target = dt(P["warmup_start_utc"]), dt(P["target_start_utc"])
    assert target - start >= timedelta(hours=max(P["lead_hours"]))
    manifest_file = FROZEN / "model_manifest.json"
    model_bundle_verified = False
    if manifest_file.is_file():
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        assert manifest["protocol_sha256"] == sha256(PROTOCOL)
        model_bundle_verified = all(sha256(FROZEN / name) == digest for name, digest in manifest["sha256"].items())
        assert model_bundle_verified
    task = {"state": "Unavailable on this OS"}
    if os.name == "nt":
        task = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive",
                                                   "-Command", TASK_QUERY], text=True, timeout=25))
    ledger = ledger_status(path, now)
    return dict(checked_at_utc=now.isoformat(), protocol_version=P["version"], task=task,
                ledger=ledger, warmup_start_utc=start.isoformat(), target_start_utc=target.isoformat(),
                target_end_exclusive_utc=P["target_end_exclusive_utc"], model_bundle_verified=model_bundle_verified,
                active_models=P["active_models"], time_only_retrospective=True,
                replacement_window_required=(now >= target and not ledger["warmup"]["qualified"]),
                remote_host_verified=False)


if __name__ == "__main__":
    info = inspect()
    json_file(WORK / "prospective_preflight.json", info)
    print(json.dumps(info, indent=2), flush=True)
