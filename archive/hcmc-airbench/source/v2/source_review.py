"""Verify public schema and code references for the V2 feasibility comparison."""

import ast
from concurrent.futures import ThreadPoolExecutor
from io import StringIO
import csv as csvlib
import hashlib
import re

import requests

from v2.common import OUT, RAW, atomic, csv, get, json_file

AQB = "https://github.com/Star-Learning/AirQualityBench"
B2 = "https://b2share.eudat.eu/records/xp9ww-efm51/files/AQbench_variables.csv?download=1"
ADS_COLLECTION = ("https://ads.atmosphere.copernicus.eu/api/catalogue/v1/collections/"
                  "cams-global-atmospheric-composition-forecasts")
LINKS = {
    "airqualitybench_repo": AQB,
    "airqualitybench_paper": "https://arxiv.org/html/2605.05854v1",
    "aqbench_variable_csv": B2,
    "aqbench_quickstart_repo": "https://gitlab.version.fz-juelich.de/esde/machine-learning/aq-bench",
    "cams_europe_spec": "https://confluence.ecmwf.int/pages/viewpage.action?pageId=514323222",
    "cams_global_collection": ADS_COLLECTION,
    "openaq_aws_spec": "https://docs.openaq.org/aws/about",
    "air4thai_catalogue": "https://envilink.go.th/en/dataset/air-quality-pm2point5",
    "healthyair_data": "https://data.mendeley.com/datasets/pk6tzrjks8/1",
    "hcmc_wrf_research": "https://aaqr.org/articles/aaqr-21-05-oa-0108",
    "hcmc_cmaq_research": "https://ees.vnuhcmjournal.com.vn/index.php/ees/article/view/851/",
}


def check(key,url):
    try:
        reply, event = get(url,timeout=15)
    except requests.RequestException as error:
        return key,None,dict(source=key,url=url,error_type=type(error).__name__)
    digest = hashlib.sha256(reply.content).hexdigest()
    retained = "html" not in reply.headers.get("Content-Type","").casefold()
    if retained:
        atomic(RAW/"catalogue"/(key+".body"),reply.content)
    return key,reply,dict(source=key,content_sha256=digest,raw_body_retained=retained,**event)


def form_values(group):
    return group.get("values", []) + [value for child in group.get("groups", []) for value in form_values(child)]


def main():
    evidence=[]; bodies={}
    with ThreadPoolExecutor(max_workers=8) as pool:
        for key,reply,event in pool.map(lambda pair: check(*pair),LINKS.items()):
            evidence.append(event)
            if reply is not None and reply.ok:
                bodies[key]=reply
    html=bodies["airqualitybench_repo"].text
    found=re.search(r'"currentOid":"([a-f0-9]{40})"',html)
    revision=found[1] if found else "main"
    prefix="https://raw.githubusercontent.com/Star-Learning/AirQualityBench/"+revision+"/"
    verified={}
    for path in ("README.md","main.py","metrics.py"):
        _, reply, event=check("airqualitybench_"+path,prefix+path)
        evidence.append(event)
        if reply is not None and reply.ok:
            if path.endswith(".py"):
                parsed=ast.parse(reply.text)
                verified[path]={"symbols":[stmt.name for stmt in parsed.body if isinstance(stmt,(ast.FunctionDef,ast.ClassDef))],
                                "lines": len(reply.text.splitlines())}
            else:
                verified[path]={"declares_hdf5_masks": bool(re.search("masks",reply.text))}
    collection=bodies["cams_global_collection"].json()
    form=next(c["href"] for c in collection["links"] if c["rel"]=="form")
    _,reply,receipt=check("cams_global_request_form",form)
    assert reply is not None and reply.ok
    evidence.append(receipt)
    controls={item["name"]:item.get("details",{}) for item in reply.json()}
    pairs=[{"step":lead,"source":"CAMS ADS form","form_sha256":receipt["content_sha256"]}
           for lead in map(int,controls["leadtime_hour"]["values"])]
    assert [p["step"] for p in pairs]==list(range(121))
    csv("cams_catalogue_leads.csv",pairs)
    groups={group["label"]:form_values(group) for group in controls["variable"]["groups"]}
    subset={name: [v for v in columns if v in ["ozone","carbon_monoxide","nitrogen_dioxide","sulphur_dioxide","2m_temperature",
            "surface_pressure","total_aerosol_optical_depth_550nm","particulate_matter_2.5um","particulate_matter_10um"]]
            for name,columns in groups.items()}
    aqbench=bodies.get("aqbench_variable_csv")
    aqbench_body=aqbench.content if aqbench is not None else (RAW/"catalogue"/"aqbench_variable_csv.body").read_bytes()
    # Match the file checksum published by B2SHARE, including when a transient request is retried from cache.
    assert hashlib.md5(aqbench_body,usedforsecurity=False).hexdigest()=="1f132d6573b9d643914e4ef680eadde8"
    if aqbench is None:
        evidence.append(dict(source="aqbench_variable_csv",url=B2,raw_body_retained=True,
                             content_sha256=hashlib.sha256(aqbench_body).hexdigest(),
                             response_body_bytes=len(aqbench_body),evidence_mode="cached_verified_publisher_md5"))
    parsed=csvlib.reader(StringIO(aqbench_body.decode("utf-8-sig")))
    schema=list(parsed)
    csv("related_source_checks.csv",evidence)
    json_file(OUT/"related_evidence.json",dict(aqb_code_git_revision=revision,aqb_verified_files=verified,
              aqbench_schema_header=schema[0],aqbench_schema_variable_rows=len(schema)-1,
              cams_form_single_multi_level=subset, cams_form_model_levels=len(controls["model_level"]["values"]),
              cams_form_inits=controls["time"]["values"], cams_form_leads=len(pairs)))


if __name__ == "__main__":
    main()
