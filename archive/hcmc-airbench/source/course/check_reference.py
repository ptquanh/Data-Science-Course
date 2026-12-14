"""Check the private research tables and record immutable checksums for their files."""
import sqlite3

import pandas as pd
from pandas.testing import assert_frame_equal

from course.release import WORK, digest, string_value_types
from v2 import checkpoint as cp


def main():
    for name in ("research_reference","research_reference_overlap"):
        directory = WORK/name
        acquired=cp.load(directory/"reference_summary.json")
        if not acquired:
            continue
        checked={}
        db_file=directory/"reference_research.sqlite"
        with sqlite3.connect(db_file.resolve().as_uri()+"?mode=ro",uri=True) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
            for path in sorted(directory.glob("*.parquet")):
                table=path.stem
                parquet=pd.read_parquet(path)
                kinds=string_value_types(parquet)
                text=pd.read_csv(path.with_suffix(".csv"),float_precision="round_trip",
                                 dtype=kinds,keep_default_na=False,na_values=[""])
                stored=pd.read_sql(f"SELECT * FROM {table} ORDER BY rowid",db).astype(kinds)
                for frame in (text,stored):
                    assert_frame_equal(parquet,frame,check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-12)
                checked[table]=len(parquet)
        cp.save(directory/"private_quality_validation.json",dict(tables=checked,sqlite_integrity="ok",
            scope="research_only",status="hold_from_official_distribution_pending_upstream_rights_and_QA"))
        files={path.name:digest(path) for path in sorted(directory.iterdir())
               if path.is_file() and path.name!="SHA256SUMS.txt"}
        cp.write(directory/"SHA256SUMS.txt","".join(f"{sha}  {asset}\n" for asset,sha in files.items()).encode())
        print(name,checked,flush=True)


if __name__=="__main__":
    main()
