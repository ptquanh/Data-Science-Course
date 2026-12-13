"""Resume month-sized, adjacent CMT8 expansion batches before the course cutoff."""
import argparse
import calendar
from datetime import datetime, timezone, timedelta

import requests

from course.native import EVIDENCE, collect_cams, collect_noaa
from v2 import checkpoint as cp

JULY_BEFORE = ["2026-06","2026-05","2026-04","2026-03","2026-02","2026-01","2025-12"]
JULY_AFTER = ["2026-08","2026-09","2026-10","2026-11"]
CUTOFF = datetime(2026,12,13,14,tzinfo=timezone(timedelta(hours=7)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",choices=["NOAA","CAMS"])
    parser.add_argument("direction",choices=["earlier","later"])
    parser.add_argument("--workers",type=int,default=12)
    parser.add_argument("--stop-new-after",type=datetime.fromisoformat,default=CUTOFF,
                        help="Deadline for starting the next batch, ISO 8601 with timezone")
    args=parser.parse_args()
    if args.stop_new_after.utcoffset() is None:
        parser.error("--stop-new-after requires a timezone")

    months=JULY_BEFORE if args.direction=="earlier" else JULY_AFTER
    for name in months:
        month=datetime.strptime(name,"%Y-%m").replace(tzinfo=timezone.utc)
        last=calendar.monthrange(month.year,month.month)[1]
        batch=EVIDENCE/f"{month:%Y%m}_{args.source.lower()}_01_{last:02}_batch.json"
        prior=cp.load(batch)
        if prior and prior.get("missing")==0:
            print(f"{args.source} {name} already validated",flush=True)
            continue
        if datetime.now(timezone.utc)>=args.stop_new_after:
            print("Batch cutoff reached; leaving the remaining months untouched",flush=True)
            break
        print(f"Starting {args.source} {name}",flush=True)
        for attempt in (1,2):
            try:
                missing=(collect_noaa(1,last,args.workers,month) if args.source=="NOAA"
                         else collect_cams(1,last,month))
                if not missing:
                    break
            except (requests.RequestException,cp.CheckpointError) as error:
                print(f"{args.source} {name} attempt {attempt}: {cp.failure(error)}",flush=True)
        else:
            print(f"Contiguous {args.direction} expansion stopped at {name} after two attempts",flush=True)
            return 1
    return 0


if __name__=="__main__":
    raise SystemExit(main())
