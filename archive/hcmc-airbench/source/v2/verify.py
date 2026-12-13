"""Verify local pilot bytes, exact matching keys and receipt-ledger semantics."""

from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
import sqlite3
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from v2 import provenance
from v2.common import OUT, RAW, ROOT, csv, json_file, now, sha256
from v2.provenance import Check

BASELINE = ROOT/"HCMC_AirBench_Final_Project_Review.zip"
BASELINE_SHA = "8c4cb5a92232f3916a5f3da47a6f48d6b8a043b9e22fc93bed1afe391e99a10d"


def provenance_tests():
    base=datetime(2024,1,1,tzinfo=timezone.utc)
    cases=[("confirmed_unavailable",None),("transport_error",None),("received",b"first"),
           ("received",b"first"),("received",b"second"),("received",b"first"),("unauthorized",None)]
    with TemporaryDirectory() as path:
        path=Path(path)
        ledger=path/"ledger.sqlite"
        for i,(status,data) in enumerate(cases):
            with closing(provenance.connect(ledger)) as conn:
                t=base+timedelta(minutes=i)
                provenance.record(conn,path,Check("fixture","endpoint","logical-key",status,t.isoformat(),t.isoformat(),payload=data))
        with closing(provenance.connect(ledger)) as conn:
            provenance.verify(conn,path)
            revisions=[dict(row) for row in conn.execute("SELECT * FROM revision ORDER BY revision_number")]
            assert len(revisions)==3 and [r["revision_number"] for r in revisions]==[1,2,3]
            assert revisions[0]["last_valid_unsuccessful_at_utc"]==provenance.stamp(base)
            assert revisions[1]["last_valid_unsuccessful_at_utc"] is None
            assert revisions[1]["preceding_different_revision_seen_at_utc"]==provenance.stamp(base+timedelta(minutes=3))
            assert revisions[0]["content_sha256"]==revisions[2]["content_sha256"]
            for sql in ("UPDATE revision SET revision_number=0", "DELETE FROM availability_check"):
                try:
                    conn.execute(sql)
                except sqlite3.IntegrityError:
                    pass
                else:
                    raise AssertionError("Append-only protection failed")
            assert conn.execute("SELECT COUNT(*) FROM availability_check").fetchone()[0]==len(cases)
    return {"fixture_attempts":len(cases),"fixture_revisions":len(revisions),"restart_and_idempotency_validated":True,
            "unauthorized_not_an_availability_bound":True,"append_only_triggers_verified":True}


def raw_manifest():
    rows=[]
    for receipt in sorted((RAW/"noaa").glob("*/*/receipt.json")):
        evidence=json.loads(receipt.read_text(encoding="utf-8"))
        idx=receipt.parent/"inventory.idx"
        assert idx.stat().st_size==evidence["index"]["response_body_bytes"]
        rows.append(dict(path=idx.relative_to(RAW).as_posix(),sha256=sha256(idx),bytes=idx.stat().st_size,scope="NOAA index"))
        for var,event in evidence["assets"].items():
            file=receipt.parent/(var+".grib2")
            digest=sha256(file)
            assert digest==event["message_sha256"] and file.stat().st_size==event["response_body_bytes"]
            rows.append(dict(path=file.relative_to(RAW).as_posix(),sha256=digest,bytes=file.stat().st_size,scope="NOAA message"))
    for path in sorted((RAW/"cams").glob("*.grib")):
        rec=json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        assert rec["sha256"]==sha256(path) and path.stat().st_size==rec["bytes"]
        rows.append(dict(path=path.relative_to(RAW).as_posix(),sha256=rec["sha256"],bytes=rec["bytes"],scope="CAMS ADS subset"))
    for receipt_file, subfolder, label, digest in (
        ("station_source_probes.csv","stations","check","sha256"),
        ("related_source_checks.csv","catalogue","source","content_sha256"),
    ):
        receipts=pd.read_csv(OUT/receipt_file)
        retained=receipts.raw_body_retained.astype(str).str.casefold().eq("true")
        for event in receipts.loc[receipts[digest].notna() & retained].to_dict("records"):
            artifact=RAW/subfolder/(event[label]+".body")
            assert sha256(artifact)==event[digest] and artifact.stat().st_size==event["response_body_bytes"]
            rows.append(dict(path=artifact.relative_to(RAW).as_posix(),sha256=event[digest],
                             bytes=artifact.stat().st_size,scope=subfolder))
    csv("raw_file_manifest.csv",rows)
    return {"objects":len(rows),"bytes":sum(item["bytes"] for item in rows)}


def baselines():
    folder=ROOT/"releases"/"v1.2"
    manifest=folder/"release_manifest.json"
    r=json.loads(manifest.read_text(encoding="utf-8"))
    assert sha256(BASELINE)==BASELINE_SHA
    for name,digest in r["file_sha256"].items():
        assert sha256(folder/name)==digest,name
    return dict(review_sha256=BASELINE_SHA, dataset_files=len(r["file_sha256"]), release_manifest_sha256=sha256(manifest))


def direct_join_checks():
    t=pd.read_csv(OUT/"temporal_paired_july2026.csv")
    times=pd.to_datetime(t.valid_time_utc,utc=True)
    assert len(t)==744 and times.nunique()==744 and (times.diff().dropna()==pd.Timedelta(hours=1)).all()
    assert t.observation.notna().sum()==742 and t.value_noaa.notna().sum()==248
    shared=t.loc[t.value_noaa.notna()]
    assert shared.observation.notna().sum()==247
    assert (pd.to_datetime(shared.valid_time_utc,utc=True).dt.hour % 3 == 0).all()
    aod=pd.read_csv(OUT/"aod_forecast_overlap.csv")
    assert len(aod)==144 and not aod[["value_noaa","value_cams"]].isna().any().any()
    pm=pd.read_csv(OUT/"multi_pollutant_join_summary.csv")
    for source in ("NOAA","CAMS"):
        pm10=pm.loc[pm.source.eq(source) & pm.variable.eq("pm10")]
        assert len(pm10)==2 and pm10.usable_pair.eq(24).all()
    ref=pd.read_csv(OUT/"reference_cmt8_overlap.csv")
    assert len(ref)==450 and not ref.usable_reference.any()
    gases_path=OUT/"derived_cams_gas_concentrations.csv"
    gas_counts={}
    if gases_path.is_file():
        g=pd.read_csv(gases_path)
        expected_pressure=(g.hybrid_a_low+g.hybrid_a_high+g.surface_pressure_pa*(g.hybrid_b_low+g.hybrid_b_high))/2
        rho=expected_pressure/(287.05*g.temperature_137_k*(1+0.6078*g.specific_humidity_137))
        obs=g.original_kg_kg.where(g.original_kg_kg.ge(0))*rho*1e9
        np.testing.assert_allclose(g.value,obs,rtol=1e-10,equal_nan=True)
        assert not g.duplicated(["station_id","init_time_utc","lead_h","variable"]).any()
        assert g.air_density_kg_m3.between(0.85,1.4).all()
        gas_counts={row.variable:int(row.usable_pair) for row in pm.loc[
            pm.semantics.eq("derived_CAMS_lowest_model_layer_vs_surface_proxy")].itertuples(index=False)}
    count = len(g) if gases_path.is_file() else 0
    crosscheck_path = OUT/"cams_gas_request_crosscheck.csv"
    crosscheck = None
    if crosscheck_path.is_file():
        pairs = pd.read_csv(crosscheck_path)
        left = pairs.message_sha256_pilot
        right = pairs.message_sha256_full
        assert pairs.same_message_sha256.eq(left.eq(right)).all()
        assert not pairs.duplicated(["station_id","valid_time_utc","variable"]).any()
        crosscheck = dict(rows=len(pairs), identical_hashes=int(left.eq(right).sum()),
                          identical_native_values=int(pairs.absolute_native_delta.eq(0).sum()))
    return dict(cams_hourly=744,shared=248,aod_model_pairs=144,reference_cmt8_overlap=len(ref),
                gas_proxy_rows=count,gas_proxy_pairs_per_variable=gas_counts,gas_request_crosscheck=crosscheck)


def main():
    win="unchecked"
    if os.name=="nt":
        win=subprocess.check_output(["powershell.exe","-NoProfile","-NonInteractive","-Command",
              "(Get-ScheduledTask -TaskName 'HCMC-AirBench-V1.1-Collector').State.ToString()"],text=True,timeout=20).strip()
        assert win=="Disabled"
    live=RAW/"live"
    with closing(provenance.connect(live/"ledger.sqlite")) as con:
        provenance.verify(con,live)
        observed=con.execute("SELECT COUNT(*) FROM availability_check").fetchone()[0]
        assert con.execute("SELECT COUNT(*) FROM revision WHERE source='CAMS'").fetchone()[0]>=1
        assert not con.execute("""SELECT 1 FROM revision AS r JOIN availability_check AS a USING(check_id)
                                  WHERE r.last_valid_unsuccessful_at_utc IS NOT NULL AND a.outcome!='received'""").fetchall()
    summary=dict(checked_at_utc=now().isoformat(),scheduler_state=win,baseline=baselines(),raw=raw_manifest(),
                 independent_pilot_counts=direct_join_checks(),live_check_rows=observed,ledger_fixture=provenance_tests())
    json_file(OUT/"v2_integrity_audit.json",summary)
    print(json.dumps(summary,indent=2),flush=True)


if __name__ == "__main__":
    main()
