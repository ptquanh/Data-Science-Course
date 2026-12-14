"""Repair verified station-name encoding before publishing the review bundles."""
import argparse
import csv
import os
from pathlib import Path
import shutil
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq

from globalairbench.release import check_release, sha256
from globalairbench.storage import load, save, write


def changes(stations, inventory_root):
    corrections={}
    for station in stations:
        info=load(inventory_root/str(station["location_id"])/"inventory.json")
        if not info or info["metadata"]["id"]!=station["location_id"]:
            continue
        fields={}
        for column, api_field in (("station_name","name"),("city","locality")):
            old,confirmed=station.get(column),info["metadata"].get(api_field)
            if not old or not confirmed or old==confirmed:
                continue
            for encoding in ("latin1","cp1252"):
                try:
                    repaired=old.encode(encoding).decode("utf8")
                except UnicodeError:
                    continue
                if repaired==confirmed:
                    fields[column]=dict(previous=old,api_confirmed=confirmed)
                    break
        if fields:
            corrections[station["station_id"]]=dict(location_id=station["location_id"],fields=fields)
    return corrections


def patch_csv(path, corrections):
    with path.open(newline="",encoding="utf8") as stream:
        reader=csv.DictReader(stream)
        fields=reader.fieldnames
        data=list(reader)
    for row in data:
        item=corrections.get(row.get("station_id"),{})
        for field,values in item.get("fields",{}).items():
            if field in row and row[field]==values["previous"]:
                row[field]=values["api_confirmed"]
    with path.open("w",newline="",encoding="utf8") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields)
        writer.writeheader()
        writer.writerows(data)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("work",type=Path)
    parser.add_argument("--live",type=Path,default=Path("data/raw/live"))
    args=parser.parse_args()
    snapshot,work=args.snapshot.resolve(),args.work.resolve()
    project=Path.cwd().resolve()
    if snapshot!=project/"releases"/"course-v1.1" or project not in work.parents:
        raise ValueError("This verification edits only the unpublished v1.1 course snapshot")
    checked=check_release(snapshot)
    stations=load(snapshot/"stations.json")
    corrected=changes(stations,args.live)
    if not corrected:
        raise ValueError("No verified text encoding difference")
    token=uuid4().hex[:8]
    stage=work/f"course-v1.1-text-stage-{token}"
    previous=work/f"course-v1.1-before-text-repair-{token}"
    shutil.copytree(snapshot,stage)
    modified=set()
    for s in stations:
        fields=corrected.get(s["station_id"],{}).get("fields",{})
        if not fields:
            continue
        for field,value in fields.items():
            s[field]=value["api_confirmed"]
        for path in sorted((stage/"table").glob(f"year=*/{s['station_id']}.parquet")):
            before=pq.ParquetFile(path).read()
            table=before
            for field,value in fields.items():
                pos=table.schema.get_field_index(field)
                updated=pa.array([value["api_confirmed"]]*len(table),type=table.schema.field(pos).type)
                table=table.set_column(pos,table.schema.field(pos),updated)
            pq.write_table(table,path,compression="zstd",row_group_size=744)
            after=pq.ParquetFile(path).read()
            keep=[name for name in before.column_names if name not in fields]
            assert before.select(keep).equals(after.select(keep))
            modified.add(path.relative_to(stage).as_posix())
    save(stage/"stations.json",stations)
    modified.add("stations.json")
    for name in ("sample.csv","freshness.csv","station_selection.csv"):
        patch_csv(stage/name,corrected)
        modified.add(name)
    previous_corrections=load(stage/"station_text_corrections.json") or {}
    combined=previous_corrections.get("changed_station_fields",{})
    for sid, values in corrected.items():
        if sid in combined:
            combined[sid]["fields"].update(values["fields"])
        else:
            combined[sid]=values
    save(stage/"station_text_corrections.json",dict(source="Authenticated OpenAQ v3 location metadata",
                                                   changed_station_fields=combined))
    modified.add("station_text_corrections.json")
    manifest=load(stage/"manifest.json")
    entries=[x for x in manifest["artifacts"] if x["path"] not in modified]
    for name in sorted(modified):
        path=stage/name
        entries.append(dict(path=name,bytes=path.stat().st_size,sha256=sha256(path)))
    entries.sort(key=lambda x:x["path"])
    manifest["artifacts"]=entries
    save(stage/"manifest.json",manifest)
    checks=entries+[dict(path="manifest.json",sha256=sha256(stage/"manifest.json"))]
    write(stage/"SHA256SUMS","".join(f"{x['sha256']}  {x['path']}\n" for x in checks).encode())
    assert check_release(stage)==checked
    os.rename(snapshot,previous)
    try:
        os.rename(stage,snapshot)
    except OSError:
        os.rename(previous,snapshot)
        raise
    assert check_release(snapshot)==checked
    print(f"Verified {len(corrected)} station text repairs ({len(combined)} in total); other Parquet columns identical in every affected file.",flush=True)


if __name__=="__main__":
    main()
