"""Render an offline Course dashboard using the V1.2 visual foundation."""
import base64
import gzip
import json
import re
from pathlib import Path

import pandas as pd

from analysis_course.common import INIT, KEY, LABEL, LEAD, OUT, RELEASE, ROOT, SOURCE, STATION, TIME, VALUE, native, read


def js(frame, orient="records"):
    return json.loads(frame.to_json(orient=orient, double_precision=11,date_format="iso"))


def source_dict(core):
    ids=["source_id","source","url","sha256","bytes","licence","collected_at_utc","byte_start","byte_end"]
    return js(core[ids].drop_duplicates("source_id").set_index("source_id"), "index")


def main():
    validation=json.loads((RELEASE/"provenance/release_validation.json").read_bytes())
    fields=KEY+[SOURCE,VALUE,LABEL,"data_track","observation_quality_flag","message_sha256"]
    base=read("course_forecast_verification",fields)
    core=read("air_forecasts",KEY+[SOURCE,"source_id","message_byte_start","message_byte_size"])
    raw_meta=read("native_forecasts",KEY+[SOURCE,"asset_id","asset_sha256","message_byte_start","message_byte_size"])
    raw_meta["native_ref"]=raw_meta.asset_id+"|"+raw_meta.asset_sha256
    raw_meta=raw_meta.drop(columns=["asset_id","asset_sha256"])
    full=native().merge(raw_meta,on=KEY+[SOURCE],validate="one_to_one")
    full["data_track"]="native_extension"
    flags=base[[STATION,TIME,"observation_quality_flag"]].drop_duplicates([STATION,TIME])
    full=full.merge(flags,on=[STATION,TIME],how="left",validate="many_to_one")
    official=base.merge(core,on=KEY+[SOURCE],how="left",validate="one_to_one")
    official=official.merge(raw_meta,on=KEY+[SOURCE],how="left",validate="one_to_one",suffixes=("","_native"))
    for key in ["message_byte_start","message_byte_size"]:
        official[key]=official[key].fillna(official[key+"_native"])
    official["native_ref"]=official.native_ref.where(official.data_track.eq("native_extension"))
    full["source_id"]=None
    columns=[STATION,SOURCE,TIME,INIT,LEAD,VALUE,LABEL,"data_track","observation_quality_flag","message_sha256",
             "native_ref","source_id","message_byte_start","message_byte_size"]

    def compact(frame):
        frame=frame.sort_values([TIME,INIT,LEAD]).copy()
        for col in (INIT,TIME):
            frame[col]=frame[col].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        return js(frame[columns],"values")

    sources=read("source_registry")
    asset=read("native_source_manifest")
    asset["native_ref"]=asset.asset_id+"|"+asset.asset_sha256
    result=pd.read_csv(OUT/"benchmark_native_results.csv",dtype={LEAD:str})
    result=result.loc[result.support.eq("common_methods")]
    result=result.loc[result.fold.eq("ALL")|result[LEAD].eq("ALL")]
    legacy=pd.read_csv(RELEASE/"benchmark/benchmark_results.csv",dtype={LEAD:str})
    legacy=legacy.loc[legacy[LEAD].eq("all")&legacy.assumed_delay_h.eq(3)]
    candidates=[ROOT/"data/course_work/checkpoint_tests/fault_injection_results.csv",
                OUT/"checkpoint_evidence.csv", ROOT.parent/"evidence/checkpoint_evidence.csv"]
    evidence=next(path for path in candidates if path.is_file())
    checkpoint=pd.read_csv(evidence)
    output=OUT/"checkpoint_evidence.csv"
    if evidence!=output:
        output.write_bytes(evidence.read_bytes())
    summary={key:validation[key] for key in
             ["forecast_rows","forecast_label_rows","independent_labeled_station_hours","official_sources",
              "official_forecast_stations","native_rows","native_init_dates","native_stats"]}
    tables=dict(summary=summary,course=compact(official),native=compact(full),
                core_sources=source_dict(read("source_manifest")),assets=js(asset.set_index("native_ref"),"index"),
                sites=js(read("stations")),sources=js(sources),scores=js(result),legacy=js(legacy),
                resume=js(checkpoint),dictionary=(RELEASE/"docs/DATA_DICTIONARY.md").read_text(encoding="utf-8"),
                month_coverage=js(read("native_daily_coverage")))
    template=(Path(__file__).parent/"dashboard.template.html").read_text(encoding="utf-8")
    prior=(ROOT/"dashboard_v12.template.html").read_text(encoding="utf-8")
    css="\n".join(re.findall(r"<style>.*?</style>",prior,re.S))
    data=base64.b64encode(gzip.compress(json.dumps(tables,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode(),
                                        compresslevel=6,mtime=0)).decode()
    dashboard=template.replace("<!-- V12_STYLE -->",css).replace("<!-- DATA -->",data)
    (OUT/"dashboard.html").write_text(dashboard,encoding="utf-8")
    print(f"Dashboard includes {len(official)} deduplicated and {len(full)} native rows",flush=True)


if __name__=="__main__":
    main()
